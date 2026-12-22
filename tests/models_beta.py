"""Beta: načítání glTF modelů jednotek (fáze 3). Jen index.html, běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/models_beta.py

Kontroly:
  1. normální běh: všechna vozidla (tank, htank, scout, raider, harv, arty, aav, heli, drone) se načtou (window.__unitGlb), v bitvě mají glTF model
     (userData.glb), indexovanou geometrii, barvu týmu (geometrie týmů se liší), věž `head` (kromě harv) nebo maják `blink` (harv), nejvýš 8 k
     trojúhelníků na vozidlo (htank výjimka), letecké (heli, drone) mají rotory spin/spin2/spinMore a ty se po krocích simulace otočí, věž tanku se při míření otáčí, každé zničené vozidlo udělá vrak bez chyby;
  2. jednotka vzniklá před dokončením načítání (soubor je zdržený) se po načtení přepne na glTF model se zachovanou pozicí a rotací;
  3. fallback: soubory vrací 404, hra běží dál s procedurálním modelem, v konzoli je jen console.warn (žádné console.error kromě
     samotného 404 prohlížeče).
  4. pěchota (soldier, rocket, hero): 1 skinned mesh, vlastní AnimationMixer na jednotku, sdílené klipy, Idle_Gun/Walk/Run/střelba/Death podle chování, mrtvola zmizí, fallback na procedurální nohy.
Snímek tanku: tests/out/hra/model_tank.png.
"""
import os, sys, time
if '--page' not in sys.argv:
    sys.argv += ['--page', 'index.html']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke
from smoke import BASE, ROOT, TEST, OUT, serve, wait_js, click
from playwright.sync_api import sync_playwright

errs = []
TYPES = ['tank', 'htank', 'scout', 'raider', 'harv', 'arty', 'aav', 'heli', 'drone']
NEW2 = ['mech', 'apc']   # fáze 10: modely připravené pro úkol 3 (jednotky zatím nejsou), jen se načtou
INF = ['soldier', 'rocket', 'hero']
# pěchota: skinned mesh + AnimationMixer (úkol 3)
ROLES = ['sniper', 'engi', 'medic']   # fáze 10: role pěchoty připravené pro úkol 3 (jen se upečou)
BLD = ['hq']   # budova Velitelství (assets/models/hq/velitelstvi.glb), je v UNITGLB jako ostatní modely
AIR = ('heli', 'drone')   # letecké: rotory (spin; heli i spin2, dron spinMore = 3 další), bez věže, bez vraku


def on_console(m):
    t = m.text
    if m.type == 'error' and 'Failed to load resource' not in t:   # 404 u fallback testu hlásí sám prohlížeč
        errs.append('console.error: ' + t)
    elif m.type == 'warning' and 'THREE.' in t:
        errs.append('console.warning: ' + t)


NORMALS_JS = """()=>{const sc=window.__dbg.scene,seen=new Set(),o={meshes:0,inst:0,badN:0,badI:0,verts:0};
  sc.traverse(m=>{if(!m.isMesh||!m.geometry)return;o.meshes++;
    if(m.isInstancedMesh){o.inst++;const a=m.instanceMatrix.array,c=m.count*16;for(let i=0;i<c;i++)if(!isFinite(a[i])){o.badI++;break;}}
    const g=m.geometry;if(seen.has(g.uuid))return;seen.add(g.uuid);const na=g.attributes.normal;if(!na)return;
    const a=na.array;o.verts+=na.count;let nb=0;for(let i=0;i<a.length;i+=3){const l=a[i]*a[i]+a[i+1]*a[i+1]+a[i+2]*a[i+2];if(!(l>=1e-8)||!isFinite(l))nb++;}if(nb){o.badN+=nb;(o.bad=o.bad||[]).push({n:nb,verts:na.count,inst:!!m.isInstancedMesh,name:m.name||m.type,mat:m.material&&m.material.type,idx:!!g.index,par:m.parent&&(m.parent.name||m.parent.type)});}});
  return o;}"""


def normals_ok(pg, label):
    """Nulová nebo NaN normála dává ve shaderu NaN a bloom z ní udělá černé blikání; instanceMatrix bez NaN."""
    r = pg.evaluate(NORMALS_JS)
    print('normály ' + label + ':', r)
    return r['badN'] == 0 and r['badI'] == 0 and r['meshes'] > 0


def new_page(ctx, route):
    pg = ctx.new_page()
    pg.set_default_timeout(120000)
    pg.add_init_script(smoke.SEED_JS)
    pg.add_init_script("try{localStorage.setItem('pp_q','low')}catch(e){}")
    pg.route(BASE + '**', route)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', on_console)
    return pg


def notfound_nat(route):
    if route.request.url.endswith('.glb'):
        return route.fulfill(status=404, body='not found')
    return serve(route)


def notfound_env(route):   # jen modely prostředí (fáze 9): stromy se vrátí na Kenney
    if route.request.url.endswith('.glb') and '/env/' in route.request.url:
        return route.fulfill(status=404, body='not found')
    return serve(route)


def window_info_ok(pg, t, lo=1000, hi=9000):
    i = pg.evaluate("(t)=>window.__ugInfo(t)", t)
    print('  model %s připraven: tris=%s dims=%s' % (t, i and i['tris'], i and [round(x, 1) for x in i['dims']]))
    return bool(i) and lo < i['tris'] < hi


COLORS_JS = '''([t])=>{const cols=tm=>{const m=window.__ugModel(t,tm),a=[];m.traverse(o=>{if(o.isMesh&&o.geometry.attributes.color)a.push(o.geometry.attributes.color.array)});return a;};
  const A=cols(0),B=cols(1);let same=0,diff=0,white=0;
  for(let k=0;k<A.length;k++)for(let i=0;i<A[k].length;i+=3){const d=Math.abs(A[k][i]-B[k][i])+Math.abs(A[k][i+1]-B[k][i+1])+Math.abs(A[k][i+2]-B[k][i+2]);
    if(d>1e-4)diff++;else{same++;if(A[k][i]>.98&&A[k][i+1]>.98&&A[k][i+2]>.98)white++;}}
  return {same:same,diff:diff,white:white};}'''


def colors_ok(pg, t, units2):
    """units2: část `team` se mezi týmy liší a část `vc` je v obou stejná (skutečné barvy); starý GLB: žádná neteamová část není bílá (1,1,1)."""
    c = pg.evaluate(COLORS_JS, [t])
    good = c['diff'] > 0 and c['same'] > 0 if units2 else c['white'] == 0 and c['diff'] > 0
    if units2 and t == 'htank':   # tank_v2: barvy vrcholů jsou z poloviny přimíchané k barvě týmu (UNITGLB.htank.vcTeam), takže 'společné' vrcholy nejsou; bílé být nesmí
        good = c['diff'] > 0 and c['white'] == 0
    print('  barvy %s (%s): týmové vrcholy %d, společné %d, bílé společné %d %s' % (t, 'units2' if units2 else 'starý GLB', c['diff'], c['same'], c['white'], 'OK' if good else 'SELHALO'))
    return good


def notfound_units2(route):   # jen nové modely: použije se dřívější GLB
    if route.request.url.endswith('.glb') and ('/units2/' in route.request.url or '/tank_v2/' in route.request.url):
        return route.fulfill(status=404, body='not found')
    return serve(route)


def start_battle(pg):
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false", 180)
    click(pg, '#mnav [data-tab=skirm]'); click(pg, '#go'); pg.wait_for_timeout(2500)
    pg.evaluate("()=>{window.__game.paused=true}")


def start_battle_fast(pg):
    """Jako start_battle, jen s méně obousměrnými voláními: při načítání hry je hlavní vlákno (SwiftShader) zaneprázdněné a každé
    volání Playwrightu čeká na snímek (jednotky sekund). Obě DOM kliknutí (záložka rychlé bitvy, Začít bitvu) jdou v jednom evaluate
    a místo pevných 2,5 s se čeká na stav 'play'."""
    pg.goto(BASE + TEST.replace(os.sep, '/'))
    wait_js(pg, "document.getElementById('go').disabled===false", 180)
    pg.evaluate("()=>{document.querySelector('#mnav [data-tab=skirm]').click();document.getElementById('go').click();}")
    wait_js(pg, "window.__game&&window.__game.state==='play'", 180)
    pg.evaluate("()=>{window.__game.paused=true}")


def run():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        ctx = b.new_context(viewport={'width': 1000, 'height': 620})

        # 1) normální načtení
        pg = new_page(ctx, serve)
        start_battle_fast(pg)
        wait_js(pg, "Object.values(window.__unitGlb).length===%d&&Object.values(window.__unitGlb).every(v=>v==='ok')" % (len(TYPES) + len(INF) + len(NEW2) + len(ROLES) + len(BLD)), 120)
        r = pg.evaluate("""(types)=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          const a=g.spawn('tank',0,hq.x+40,hq.z+40),en=g.spawn('tank',1,hq.x+75,hq.z+50),h=g.spawn('htank',0,hq.x+60,hq.z+40);
          g.cam.x=a.x;g.cam.z=a.z+10;g.cam.dist=70;
          return {glb:!!a.mesh.userData.glb,glbEn:!!en.mesh.userData.glb,glbH:!!h.mesh.userData.glb,head:!!a.mesh.userData.head,id:a.id,idE:en.id,info:window.__ugInfo('tank'),state:window.__unitGlb,src:window.__unitGlbSrc};}""", TYPES)
        print('glTF tank:', {k: r[k] for k in ('glb', 'glbEn', 'glbH', 'head', 'state')})
        print('zdroj modelů (units2 = fáze 10, old = záloha):', r['src'])
        ok &= all(r['src'].get(t) == ('tank_v2' if t == 'htank' else 'units2') for t in TYPES + NEW2)   # nové modely, ne fallback (htank = vlastní model tank_v2)
        ok &= all([window_info_ok(pg, t) for t in NEW2])
        ok &= all([colors_ok(pg, t, True) for t in ('tank', 'htank', 'scout')])
        ok &= all([window_info_ok(pg, t, 6000, 9000) for t in ROLES])   # role pěchoty: tělo ~7,8 k + doplňky
        ok &= r['glb'] and r['glbEn'] and r['glbH'] and r['head'] and all(v == 'ok' for v in r['state'].values())
        rh = pg.evaluate("()=>{const g=window.__game,o={};g.ents.filter(e=>e.type==='hq').forEach(e=>{o['t'+e.team]=!!e.mesh.userData.glb;});o.info=window.__ugInfo('hq');return o;}")
        print('budova hq z GLB:', rh)
        ri = pg.evaluate("()=>window.__ugInfo('htank')")
        print('htank (tank_v2) info:', ri)
        ok &= ri and abs(ri['dims'][2] - 12.2) < .05 and ri['tris'] > 6500   # 12,2 m s hlavní (11,43 m × 1,067), ~7,5 k trojúhelníků
        ok &= rh['t0'] and rh['t1'] and r['src'].get('hq') == 'hq' and rh['info'] and abs(rh['info']['dims'][0] - 16.2) < .3 and abs(rh['info']['dims'][1] - 7.2) < .2 and abs(rh['info']['dims'][2] - 11.8) < .2   # 16 x 12 x 7 m
        # míření: nepřítel v dostřelu, věž se musí otočit od výchozího natočení
        pg.evaluate("""([i,j])=>{const g=window.__game,a=g.ents.find(e=>e.id===i),e=g.ents.find(x=>x.id===j);a.face=0;a.mesh.rotation.y=0;e.hp=e.maxhp=1e9;for(let k=0;k<15;k++){e.x=a.x+50;e.z=a.z+30;a.target=e;g.step(0.1,1);}}   // cíl pevně na azimutu ~1,03 rad (AI by ho jinak posouvala)""", [r['id'], r['idE']])
        hr = pg.evaluate("([i])=>{const a=window.__game.ents.find(e=>e.id===i);return Math.abs(a.mesh.userData.head.rotation.y)}", [r['id']])
        print('natočení věže při míření (rad):', round(hr, 3))
        ok &= normals_ok(pg, 'jednotky')
        ok &= hr > 0.05
        pg.wait_for_timeout(1200)
        pg.screenshot(path=os.path.join(OUT, 'model_tank.png'))
        per = pg.evaluate("""(types)=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');
          const per={};types.forEach((t,i)=>{const u0=g.spawn(t,0,hq.x+20+i*9,hq.z+90),u1=g.spawn(t,1,hq.x+20+i*9,hq.z+105);
            const ms=[];u0.mesh.traverse(o=>{if(o.isMesh)ms.push(o)});
            per[t]={glb:!!u0.mesh.userData.glb&&!!u1.mesh.userData.glb,head:!!u0.mesh.userData.head,blink:!!u0.mesh.userData.blink,spin:!!u0.mesh.userData.spin,spin2:!!u0.mesh.userData.spin2,more:(u0.mesh.userData.spinMore||[]).length,indexed:ms.every(o=>!!o.geometry.index),
              team:(function(){let s0=0,s1=0;u0.mesh.traverse(o=>{if(o.isMesh&&o.geometry.attributes.color)s0+=o.geometry.attributes.color.array.reduce((x,y)=>x+y,0)});u1.mesh.traverse(o=>{if(o.isMesh&&o.geometry.attributes.color)s1+=o.geometry.attributes.color.array.reduce((x,y)=>x+y,0)});return Math.abs(s0-s1)>1e-3;})(),
              tris:window.__ugInfo(t).tris,wreck:null,id:u0.id,id1:u1.id};});
          return per;}""", TYPES)
        r['per'] = per
        for t, d in r['per'].items():
            exp_head = t != 'harv' and t not in AIR
            good = d['glb'] and d['indexed'] and d['team'] and d['head'] == exp_head and d['blink'] == False and (d['tris'] <= 8000 or t == 'htank')
            if t in AIR:   # rotory: heli spin + spin2, dron spin + 3 další; ostatní typy žádný spin
                good = good and d['spin'] and d['spin2'] == (t == 'heli') and d['more'] == (3 if t == 'drone' else 0)
            else:
                good = good and not d['spin']
            print('  %-7s glb=%s indexed=%s tým=%s head=%s blink=%s spin=%s/%s/%d tris=%d %s' % (t, d['glb'], d['indexed'], d['team'], d['head'], d['blink'], d['spin'], d['spin2'], d['more'], d['tris'], 'OK' if good else 'SELHALO'))
            ok &= good
        # rotory se točí: po několika krocích simulace se úhel změní (spin heli, spin2 heli, všechny 4 rotory dronu)
        sp = pg.evaluate("""([ids])=>{const g=window.__game,res={};ids.forEach(([t,i])=>{const a=g.ents.find(e=>e.id===i),u=a.mesh.userData;
            const rs=[u.spin].concat(u.spin2?[u.spin2]:[],u.spinMore||[]),b=rs.map(o=>o.rotation.x+o.rotation.y);res[t]={b:b,rs:rs};});
          g.step(0.1,10);
          Object.keys(res).forEach(t=>{res[t]=res[t].rs.map((o,k)=>Math.abs(o.rotation.x+o.rotation.y-res[t].b[k])>.5);});return res;}""", [[[t, r['per'][t]['id']] for t in AIR]])
        print('rotory se točí:', sp)
        ok &= all(all(v) and len(v) > 0 for v in sp.values())
        # vraky: každé vozidlo zničit (makeWreck volá buildModel + traverse), bez chyby
        wr = pg.evaluate("""([ids])=>{const g=window.__game;const res=[];ids.forEach(i=>{const a=g.ents.find(e=>e.id===i);if(!a){res.push(false);return;}g.damage(a,1e6,null);});g.step(0.1,5);
          ids.forEach(i=>{const a=g.ents.find(e=>e.id===i);res.push(!a||a.dead)});return res;}""", [[r['id']] + [d['id'] for d in r['per'].values()] + [d['id1'] for d in r['per'].values()]])
        print('vraky glTF vozidel, zničeno:', all(wr), len(wr)); ok &= all(wr)
        # pěchota (skinned, mixer): načtení, 1 skinned mesh, barva týmu, sdílené klipy, Walk/Run podle rychlosti, střelba po fire, Death po kill
        inf = pg.evaluate("""(types)=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq'),res={};
          types.forEach((t,i)=>{
            const a=g.spawn(t,0,hq.x-90+i*8,hq.z-90),b=g.spawn(t,1,hq.x-90+i*8,hq.z-400);
            const sk=[];a.mesh.traverse(o=>{if(o.isSkinnedMesh)sk.push(o)});
            const col=m=>{let s=0;m.traverse(o=>{if(o.isMesh&&o.geometry.attributes.color)s+=o.geometry.attributes.color.array.reduce((x,y)=>x+y,0)});return s};
            const an=a.mesh.userData.anim,bn=b.mesh.userData.anim;
            res[t]={glb:!!a.mesh.userData.glb&&!!b.mesh.userData.glb,mixer:!!an&&!!bn&&an.mixer!==bn.mixer,skinned:sk.length,indexed:sk.every(o=>!!o.geometry.index),team:Math.abs(col(a.mesh)-col(b.mesh))>1e-3,
              shared:!!an&&an.clips===bn.clips&&an.clips.Run===bn.clips.Run&&an.act!==bn.act,cur0:an&&an.cur,tris:window.__ugInfo(t).tris,legL:!!a.mesh.userData.legL,id:a.id,idb:b.id};
            g.damage(b,1e9,null);});
          return res;}""", INF)
        print('pěchota:', inf)
        for t, d in inf.items():
            good = d['glb'] and d['mixer'] and d['skinned'] == 1 and d['indexed'] and d['team'] and d['shared'] and d['cur0'] == 'Idle_Gun' and d['tris'] <= 8200 and not d['legL']
            print('  %-8s glb=%s mixer=%s skinned=%s indexed=%s tým=%s sdílené klipy=%s start=%s tris=%d %s' % (t, d['glb'], d['mixer'], d['skinned'], d['indexed'], d['team'], d['shared'], d['cur0'], d['tris'], 'OK' if good else 'SELHALO'))
            ok &= good
        # animace podle chování: stání -> Walk (pomalu) -> Run (rychle) -> střelba po fire -> stání -> Death po kill (mrtvola leží a po čase zmizí)
        an = pg.evaluate("""(ids)=>{const g=window.__game,res={};
          Object.keys(ids).forEach(t=>{
            const a=g.ents.find(e=>e.id===ids[t]);
            const r={};g.cam.x=a.x;g.cam.z=a.z;g.cam.dist=60;a.wantFace=null;
            const cur=()=>a.mesh.userData.anim.cur,mv=d=>{for(let k=0;k<6;k++){a.x+=d;g.step(0.1,1);}};
            g.step(0.1,3);r.idle=cur();
            mv(0.2);r.walk=cur();mv(0.7);r.run=cur();
            g.step(0.1,5);r.stop=cur();
            const en=g.spawn('harv',1,a.x+25,a.z);en.hp=en.maxhp=1e9;en.mesh.visible=true;a.target=null;
            g.fire(a,en);g.step(0.1,1);r.shoot=cur();
            g.damage(en,1e9,null);g.step(0.1,8);r.after=cur();
            g.damage(a,1e9,null);
            r.death=a.mesh.userData.anim.cur;r.corpse=g.CORPSES.some(c=>c.m===a.mesh);r.inScene=!!a.mesh.parent;
            g.corpsesUpdate(0.3);g.corpsesUpdate(0.3);r.clipTime=a.mesh.userData.anim.cp.time;
            for(let k=0;k<8;k++)g.corpsesUpdate(2);
            r.gone=!a.mesh.parent&&!g.CORPSES.some(c=>c.m===a.mesh);
            res[t]=r;});
          return res;}""", {t: d['id'] for t, d in inf.items()})
        print('animace pěchoty:', an)
        for t, q in an.items():
            good = (q['idle'] == 'Idle_Gun' and q['walk'] == 'Walk' and q['run'] == 'Run' and q['stop'] == 'Idle_Gun' and q['shoot'] in ('Idle_Gun_Shoot', 'Gun_Shoot', 'Run_Shoot')
                    and q['after'] == 'Idle_Gun' and q['death'] == 'Death' and q['corpse'] and q['inScene'] and q['clipTime'] > .3 and q['gone'])
            print('  %-8s %s' % (t, 'OK' if good else 'SELHALO'))
            ok &= good
        # 5d, 6c) low na téže stránce (serve, pp_q=low): stromy zůstanou primitivní, lampy a ploty se nestahují, auta z glTF (dřív samostatné stránky)
        r = pg.evaluate("()=>({st:Object.values(window.__natGlb),m:window.__treeLod().meshes})")
        print('stromy low:', r); ok &= all(v == 'skip' for v in r['st']) and r['m'] == 0
        wait_js(pg, "window.__propsGlb.car_sedan==='ok'&&window.__propsGlb.car_hatch==='ok'&&window.__propsGlb.car_suv==='ok'", 120)
        r = pg.evaluate("()=>{const P=window.__props();return {glb:P.glb,procedural:P.procedural,lampSpots:P.lampSpots,fences:P.fences,lamps:P.lamps}}")
        print('prvky low:', r); ok &= r['glb']['lamp'] == 'skip' and r['glb']['fence'] == 'skip' and not r['procedural'] and r['lampSpots'] == 0 and r['fences'] == 0 and r['lamps'] == 0
        pg.close()

        # 2) přepnutí jednotky vzniklé před načtením: požadavky na .glb se podrží, dokud test nespawnuje tank
        held = []
        def hold(route):
            if route.request.url.endswith('.glb'):
                held.append(route)
                return
            return serve(route)
        pg = new_page(ctx, hold)
        start_battle_fast(pg)
        r = pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');const a=g.spawn('tank',0,hq.x+30,hq.z+30);a.mesh.rotation.y=1.1;
          return {glb:!!a.mesh.userData.glb,id:a.id,x:a.mesh.position.x,y:a.mesh.position.y,z:a.mesh.position.z,ry:a.mesh.rotation.y,st:window.__unitGlb.tank};}""")
        print('před načtením:', r, 'podržených požadavků:', len(held))
        ok &= (not r['glb']) and len(held) >= 1
        for rt in held:
            serve(rt)
        wait_js(pg, "window.__unitGlb.tank==='ok'", 120)
        r2 = pg.evaluate("""([i])=>{const a=window.__game.ents.find(e=>e.id===i);return {glb:!!a.mesh.userData.glb,x:a.mesh.position.x,y:a.mesh.position.y,z:a.mesh.position.z,ry:a.mesh.rotation.y,inScene:!!a.mesh.parent};}""", [r['id']])
        print('po načtení:', r2)
        ok &= r2['glb'] and r2['inScene'] and abs(r2['x'] - r['x']) < 1e-6 and abs(r2['z'] - r['z']) < 1e-6 and abs(r2['ry'] - r['ry']) < 1e-6
        pg.close()

        # 2b) units2 vrací 404: každé vozidlo se vrátí na dřívější GLB (src = old), věž a rotory zůstanou
        pg = new_page(ctx, notfound_units2)
        start_battle_fast(pg)
        wait_js(pg, "Object.values(window.__unitGlb).length===%d&&Object.values(window.__unitGlb).every(v=>v!=='loading')" % (len(TYPES) + len(INF) + len(NEW2) + len(ROLES) + len(BLD)), 120)
        r = pg.evaluate('''()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');const a=g.spawn('tank',0,hq.x+30,hq.z+30),h=g.spawn('heli',0,hq.x+50,hq.z+30);g.step(0.1,5);
          return {src:window.__unitGlbSrc,st:window.__unitGlb,glb:!!a.mesh.userData.glb,head:!!a.mesh.userData.head,spin:!!h.mesh.userData.spin&&!!h.mesh.userData.spin2};}''')
        print('units2 404 -> dřívější GLB:', r)
        ok &= all([colors_ok(pg, t, False) for t in ('tank', 'htank')])   # COLOR_0 starých GLB (samé 1,1,1) se nesmí číst
        ok &= all(r['src'].get(t) == 'old' and r['st'][t] == 'ok' for t in TYPES) and r['st']['mech'] == 'fail' and r['st']['apc'] == 'fail' and r['glb'] and r['head'] and r['spin']
        pg.close()

        # 2c) vlastní model htank (tank_v2) vrací 404: zálohou je units2/htank.glb, věž zůstane
        def notfound_v2(route):
            if route.request.url.endswith('.glb') and '/tank_v2/' in route.request.url:
                return route.fulfill(status=404, body='not found')
            return serve(route)
        pg = new_page(ctx, notfound_v2)
        start_battle_fast(pg)
        wait_js(pg, "Object.values(window.__unitGlb).length===%d&&Object.values(window.__unitGlb).every(v=>v!=='loading')" % (len(TYPES) + len(INF) + len(NEW2) + len(ROLES) + len(BLD)), 120)
        r = pg.evaluate('''()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');const a=g.spawn('htank',0,hq.x+30,hq.z+30);g.step(0.1,5);
          return {src:window.__unitGlbSrc.htank,st:window.__unitGlb.htank,glb:!!a.mesh.userData.glb,head:!!a.mesh.userData.head,info:window.__ugInfo('htank')};}''')
        print('tank_v2 404 -> units2/htank:', r)
        ok &= r['src'] == 'units2' and r['st'] == 'ok' and r['glb'] and r['head']
        pg.close()

        # 3) fallback: 404
        def notfound(route):
            if route.request.url.endswith('.glb'):
                return route.fulfill(status=404, body='not found')
            return serve(route)
        warns = []
        pg = new_page(ctx, notfound)
        pg.on('console', lambda m: warns.append(m.text) if m.type == 'warning' else None)
        start_battle_fast(pg)
        wait_js(pg, "window.__unitGlb&&Object.values(window.__unitGlb).every(v=>v==='fail')", 60)
        r = pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');const a=g.spawn('tank',0,hq.x+30,hq.z+30);g.step(0.1,30);
          return {glb:!!a.mesh.userData.glb,head:!!a.mesh.userData.head,state:window.__unitGlb};}""")
        print('fallback 404:', r, 'varování:', [w[:90] for w in warns if 'glTF' in w])
        ok &= (not r['glb']) and r['head'] and r['state']['tank'] == 'fail' and any('glTF' in w for w in warns)
        rh = pg.evaluate("()=>{const g=window.__game,o={};g.ents.filter(e=>e.type==='hq').forEach(e=>{o['t'+e.team]=!!e.mesh.userData.glb;o['k'+e.team]=e.mesh.children.length;});return o;}")
        print('fallback hq (procedurální):', rh)
        ok &= (not rh['t0']) and (not rh['t1']) and rh['k0'] > 0 and rh['k1'] > 0
        r = pg.evaluate("()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq');const a=g.spawn('soldier',0,hq.x+30,hq.z+30);const h=g.spawn('hero',0,hq.x+34,hq.z+30);g.step(0.1,10);return {leg:!!a.mesh.userData.legL,anim:!!a.mesh.userData.anim,hleg:!!h.mesh.userData.legL,st:window.__unitGlb.soldier+'/'+window.__unitGlb.hero}}")
        print('fallback pěchoty:', r)
        ok &= r['leg'] and not r['anim'] and r['hleg'] and r['st'] == 'fail/fail'
        pg.close()
        # 5) stromy z glTF (Kenney Nature Kit, fáze 4 úkol 3): na high se načtou, blízké stromy dostanou model (LOD), po zničení stromu žádná chyba, na low zůstanou primitivní
        def high_page(route_fn):
            q = new_page(ctx, route_fn)
            q.add_init_script("try{localStorage.setItem('pp_q','high')}catch(e){}")
            return q
        pg = high_page(serve)
        start_battle_fast(pg)
        wait_js(pg, "Object.values(window.__envGlb).every(v=>v==='ok')&&Object.values(window.__natGlb).length===5&&Object.values(window.__natGlb).every(v=>v==='skip')", 120)   # fáze 9: nové modely mají přednost, Kenney se nenačítá
        r = pg.evaluate("""()=>{const L=window.__treeLod(),g=window.__game;if(!L.sample)return {err:'bez stromu'};
          g.cam.x=L.sample.x;g.cam.z=L.sample.z;L.refresh();const M=window.__treeLod();
          const meshes=window.__dbg.scene.children.filter(o=>o.isInstancedMesh);
          return {state:window.__natGlb,meshes:M.meshes,total:M.total,per:M.per,cap:M.cap,s:L.sample,nIM:meshes.length};}""")
        print('stromy glTF:', r)
        ok &= 'err' not in r and r['meshes'] == 4 and 0 < r['total'] <= r['cap'] and sum(r['per'].values()) == r['total'] and r['per']['tree_pine_a'] + r['per']['tree_spruce_a'] > 0
        r2 = pg.evaluate("""([x,z])=>{const L=window.__treeLod(),t0=L.total,in0=L.inSet(x,z);L.crush(x,z);L.refresh();const M=window.__treeLod();window.__game.step(0.1,5);return {before:t0,after:M.total,in0:in0,in1:L.inSet(x,z)};}""", [r['s']['x'], r['s']['z']])
        print('po zničení stromu:', r2)
        ok &= r2['in0'] and not r2['in1'] and r2['after'] >= r2['before'] - 4   # zničený strom z modelů zmizí (celkový počet nemusí klesnout: rozpočet trojúhelníků uvolní místo dalšímu stromu)
        pg.screenshot(path=os.path.join(OUT, 'model_trees.png'))
        ok &= normals_ok(pg, 'stromy')
        # 6) drobné prvky z glTF na téže stránce (high, serve; dřív samostatná stránka)
        wait_js(pg, "Object.values(window.__propsGlb).length===5&&Object.values(window.__propsGlb).every(v=>v==='ok')", 120)
        r = pg.evaluate("""()=>{const g=window.__game,hq=g.ents.find(e=>e.team===0&&e.type==='hq'),P=window.__props(),n=P.near(hq.x,hq.z);
          if(!n.lamp||!n.fence)return {err:'bez lampy/plotu',n:n};
          g.cam.x=n.fence[0];g.cam.z=n.fence[1];P.refresh();const A=window.__props();
          g.cam.x=n.lamp[0];g.cam.z=n.lamp[1];P.refresh();const B=window.__props();
          return {glb:A.glb,park:A.park,park2:A.park2,carsTri:A.carsTri,parkTri:A.parkTri,park2Tri:A.park2Tri,procedural:A.procedural,fences:A.fences,lamps:B.lamps,lampSpots:B.lampSpots,houses:A.fenceHouses};}""")
        print('prvky glTF:', r)
        ok &= 'err' not in r and r['park'] > 0 and r['park2'] > 0 and not r['procedural']
        ok &= all(100 < r[k] <= 320 for k in ('carsTri', 'parkTri', 'park2Tri')) and r['parkTri'] != r['park2Tri']
        ok &= r['fences'] > 0 and r['fences'] <= 1400 and r['lamps'] > 0 and r['lamps'] <= 400 and r['lampSpots'] > 0 and r['houses'] > 0
        pg.screenshot(path=os.path.join(OUT, 'model_props.png'))
        ok &= normals_ok(pg, 'prvky (auta, lampy, ploty)')
        pg.close()
        pg = high_page(notfound_env)   # modely prostředí chybí: stromy se vrátí na Kenney Nature Kit
        start_battle_fast(pg)
        wait_js(pg, "Object.values(window.__natGlb).length===5&&Object.values(window.__natGlb).every(v=>v==='ok')", 120)
        r = pg.evaluate("""()=>{const L=window.__treeLod(),g=window.__game;if(!L.sample)return {err:'bez stromu'};g.cam.x=L.sample.x;g.cam.z=L.sample.z;L.refresh();const M=window.__treeLod();return {meshes:M.meshes,total:M.total,per:M.per,env:window.__envGlb};}""")
        print('stromy Kenney (záloha):', r)
        ok &= 'err' not in r and r['meshes'] == 5 and r['total'] > 0 and all(v == 'fail' for v in r['env'].values())
        pg.close()
        pg = high_page(notfound_nat)   # všechny .glb vrací 404: stromy i prvky (dřív dvě stránky)
        start_battle_fast(pg)
        wait_js(pg, "Object.values(window.__natGlb).every(v=>v==='fail')", 60)
        r = pg.evaluate("()=>{const L=window.__treeLod();return {meshes:L.meshes,total:L.total}}")
        print('stromy fallback 404:', r); ok &= r['meshes'] == 0 and r['total'] == 0
        wait_js(pg, "Object.values(window.__propsGlb).every(v=>v==='fail')", 60)
        r = pg.evaluate("()=>{const P=window.__props();return {procedural:P.procedural,lampSpots:P.lampSpots,fences:P.fences,lamps:P.lamps,park2:P.park2,parkTri:P.parkTri}}")
        print('prvky fallback 404:', r); ok &= r['procedural'] and r['lampSpots'] == 0 and r['fences'] == 0 and r['lamps'] == 0 and r['park2'] == 0 and r['parkTri'] > 50
        pg.close()
        b.close()
    print('chyby v konzoli:', errs[:5]); ok &= not errs
    print('VÝSLEDEK:', 'OK' if ok else 'SELHALO')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    smoke.build_test_copy()
    try:
        run()
    finally:
        t = os.path.join(ROOT, TEST)
        if os.path.exists(t):
            os.remove(t)
