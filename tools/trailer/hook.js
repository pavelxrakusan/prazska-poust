// Háčky pro render trailerů. Vkládá se na konec IIFE v kopii beta/index.html (jako EXTRA v tests/smoke.py),
// takže vidí vnitřní proměnné hry. Originál beta/index.html se nemění.
window.__tr = (function () {
  var T = {ev: [], cur: null, hidden: true};
  var vt = function () { return window.__vt ? window.__vt() : 0; };
  T.vt = vt;

  // --- mlha války pryč: celé okolí je prozkoumané a viditelné, nepřátelé a budovy jsou vidět ---
  Object.defineProperty(FOGOFF, 'value', {get: function () { return 1; }, set: function () {}});
  fogUpdate = function () {
    VIS.fill(1); EXPL.fill(1); FOGD.fill(255); fogTex.needsUpdate = true;
    for (var i = 0; i < ents.length; i++) { var e = ents[i]; if (e.dead) continue; if (e.b) e.seen = true; e.mesh.visible = true; }
    for (i = 0; i < fields.length; i++) { var f = fields[i]; f.known = true; if (f.amt > 0) f.mesh.visible = true; }
  };

  // --- záznam zvukových událostí (pro music.py): čas ve videu, vzdálenost od kamery ---
  var _ab = auBoom, _as = auShot;
  function dcam(x, z) { var p = camera.position; return Math.hypot(p.x - x, p.z - z); }
  auBoom = function (x, z, s, sand) {
    if (T.rec) T.ev.push(['b', T.tgNow, Math.round(dcam(x, z)), Math.round(s * 10) / 10, sand ? 1 : 0]);
    return _ab(x, z, s, sand);
  };
  auShot = function (u, w) {
    if (T.rec) { var d = dcam(u.x, u.z); if (d < 600) T.ev.push(['s', T.tgNow, Math.round(d), w]); }
    return _as(u, w);
  };

  // --- volná kamera: oko E a cíl L (světové souřadnice, výška AGL), fov ---
  var _uc = updateCam, _po = pitchOf;
  T.free = null;
  var kx = 0, kz = 0;
  updateCam = function (dt) {
    var c = T.free;
    if (!c) { _uc(dt); return; }
    var ex = c.e[0], ez = c.e[1], tx = c.l[0], tz = c.l[1];
    var ey = Math.max(H(ex, ez) + c.e[2], H(ex, ez) + 1.6), ty = H(tx, tz) + c.l[2];
    // pro herní systémy (stíny, LOD, mlha): ať kamera "stojí" na cíli ve stejné vzdálenosti
    var dd = Math.hypot(ex - tx, ez - tz);
    cam.x = tx; cam.z = tz; cam.dist = Math.max(40, Math.hypot(dd, ey - ty)); cam.yaw = Math.atan2(ex - tx, ez - tz);
    _uc(dt);
    var amp = Math.min(shake, .12) * 5;
    camera.position.set(ex + Math.sin(c.n * 37.1) * amp, ey + Math.sin(c.n * 53.7 + 1) * amp, ez + Math.sin(c.n * 29.3 + 2) * amp);
    camera.lookAt(tx, ty, tz);
    if (Math.abs(camera.fov - c.fov) > 1e-3) { camera.fov = c.fov; camera.updateProjectionMatrix(); PSCALE.value = renderer.domElement.height / (2 * Math.tan(camera.fov * Math.PI / 360)); }
  };

  // --- čas dne: TOD=(0.30+time/DAYLEN)%1 (viz tests/compare.py: 300 = poledne, 975 = noc) ---
  T.setTime = function (t) { time = t; };
  T.getTime = function () { return time; };
  T.DAYLEN = function () { return DAYLEN; };

  // --- pomocné funkce ---
  T.info = function () {
    var secs = SECTORS.map(function (s) { return [s.x | 0, s.z | 0, s.owner]; });
    return {HALF: HALF, BASEP: BASEP, WOX: WOX, WOZ: WOZ, state: state, nb: MAPD.b.length, nr: MAPD.r.length, na: MAPD.a.length, ents: ents.length, secs: secs.length, fov: camera.fov};
  };
  T.H = function (x, z) { return H(x, z); };
  T.mapd = function () { return MAPD; };
  T.hide = function () { var s = document.createElement('style'); s.textContent = 'body>*:not(#c):not(#trl){display:none!important}#c{display:block!important}'; document.head.appendChild(s); };
  T.setQ = function () { return window.__q ? window.__q() : null; };
  T.counts = function () { var n = [0, 0, 0]; ents.forEach(function (e) { if (!e.dead) n[e.team]++; }); return n; };
  T.mini = function () { return miniBg.toDataURL('image/png'); };
  T.setPost = function (b) { setPost(b); };
  T.shadows = function (b) { shadowsOn = b; };
  T.ri = function () { return {calls: renderer.info.render.calls, tris: renderer.info.render.triangles}; };

  // --- hledání míst: ulice mezi vysokými domy (kolona), lesy ---
  T.findStreets = function (minTall, limit) {
    var B = MAPD.b, cent = [];
    B.forEach(function (b) { var p = pts(b[2], .5), n = p.length; if (n < 3) return; var cx = 0, cz = 0; for (var i = 0; i < n; i++) { cx += p[i][0]; cz += p[i][1]; } cent.push([cx / n, cz / n, b[1], b[0]]); });
    var out = [];
    MAPD.r.forEach(function (r) {
      if (r[1] === 2 || r[0] > 3) return;
      var p = pts(r[2], 1); if (p.length < 2) return;
      var i = 0;
      while (i < p.length - 1) {
        // souvislý přímý úsek
        var j = i + 1, a = Math.atan2(p[j][1] - p[i][1], p[j][0] - p[i][0]), len = Math.hypot(p[j][0] - p[i][0], p[j][1] - p[i][1]);
        while (j < p.length - 1) { var a2 = Math.atan2(p[j + 1][1] - p[j][1], p[j + 1][0] - p[j][0]); if (Math.abs(Math.atan2(Math.sin(a2 - a), Math.cos(a2 - a))) > .12) break; len += Math.hypot(p[j + 1][0] - p[j][0], p[j + 1][1] - p[j][1]); j++; }
        if (len >= 120 && Math.abs(p[i][0]) < HALF - 150 && Math.abs(p[i][1]) < HALF - 150) {
          var dx = (p[j][0] - p[i][0]), dz = (p[j][1] - p[i][1]), L = Math.hypot(dx, dz), nx = -dz / L, nz = dx / L, sc = 0, hs = 0, ns = Math.floor(L / 15);
          for (var s2 = 0; s2 <= ns; s2++) {
            var x = p[i][0] + dx * s2 / ns, z = p[i][1] + dz * s2 / ns, lt = 0, rt = 0;
            for (var k = 0; k < cent.length; k++) { var c = cent[k]; if (c[2] < minTall) continue; var ex = c[0] - x, ez = c[1] - z; if (Math.abs(ex) > 45 || Math.abs(ez) > 45) continue; var side = ex * nx + ez * nz; if (Math.abs(side) > 10 && Math.abs(side) < 45) { if (side > 0) lt = Math.max(lt, c[2]); else rt = Math.max(rt, c[2]); } }
            if (lt && rt) { sc++; hs += Math.min(lt, rt); }
          }
          if (sc >= 4) out.push({sc: sc, h: Math.round(hs / sc), cls: r[0], a: [Math.round(p[i][0]), Math.round(p[i][1])], b: [Math.round(p[j][0]), Math.round(p[j][1])], len: Math.round(L)});
        }
        i = j;
      }
    });
    out.sort(function (x, y) { return y.sc - x.sc; });
    return out.slice(0, limit || 12);
  };
  T.findForests = function (limit) {
    var out = [];
    MAPD.a.forEach(function (a) {
      if (a[0] !== 'forest') return;
      var rs = ringsOf(a), b = bboxR(rs), best = null, bs = 0;
      for (var x = Math.max(b[0], -HALF + 150); x <= Math.min(b[2], HALF - 150); x += 25) for (var z = Math.max(b[1], -HALF + 150); z <= Math.min(b[3], HALF - 150); z += 25) {
        var ok = 0; for (var i = -4; i <= 4; i++) for (var j = -4; j <= 4; j++) if (pipR(x + i * 25, z + j * 25, rs)) ok++;
        if (ok > bs) { bs = ok; best = [Math.round(x), Math.round(z)]; }
      }
      if (best && bs >= 60) out.push({p: best, sc: bs});
    });
    out.sort(function (x, y) { return y.sc - x.sc; });
    return out.slice(0, limit || 8);
  };

  // --- snímek scény: WebGL canvas + vinětace (titulky a přechody jsou zvlášť v overlay.js, skládají se až po interpolaci na 30 fps) ---
  T.plan = null;
  var cv2 = null, cx2 = null;
  T.grab = function (tg, quality) {
    var P = T.plan, W = P.W, Hh = P.H;
    if (!cv2) { cv2 = document.createElement('canvas'); cv2.width = W; cv2.height = Hh; cx2 = cv2.getContext('2d'); }
    var g = cx2;
    g.drawImage(document.getElementById('c'), 0, 0, W, Hh);
    var rg = g.createRadialGradient(W / 2, Hh / 2, Math.min(W, Hh) * .35, W / 2, Hh / 2, Math.hypot(W, Hh) * .6);
    rg.addColorStop(0, 'rgba(0,0,0,0)'); rg.addColorStop(1, 'rgba(0,0,0,.5)');
    g.fillStyle = rg; g.fillRect(0, 0, W, Hh);
    return cv2.toDataURL('image/jpeg', quality || .95);
  };
  // jeden snímek hry (virtuální čas) + hotový obraz
  T.tgNow = 0;
  T.frame = function (dt, tg, quality) { T.tgNow = Math.round(tg * 1000) / 1000; window.__pump(dt); return T.grab(tg, quality); };
  T.fonts = function () { return Promise.all([document.fonts.load('700 40px PPOrb', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ abc 0123456789 ©·.:/-'), document.fonts.load('500 40px PPOrb', 'abcdefghijklmnopqrstuvwxyz ©·.:/-'), document.fonts.load('700 40px PPOrb', 'ŘŠČŽÝÁÍÉŮŤĎŇĚÓÚřšč')]).then(function (a) { return a.map(function (x) { return x.length; }).join('/') + ' ' + document.fonts.check('700 40px PPOrb'); }); };

  T.sync = function () { var gl = renderer.getContext(), px = new Uint8Array(4); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); return px[0]; };
  T.top = function () {
    var out = [];
    scene.children.forEach(function (o, i) {
      var tr = 0, n = 0;
      o.traverse(function (m) { if ((m.isMesh || m.isPoints) && m.geometry) { n++; var g = m.geometry, c = g.index ? g.index.count : (g.attributes.position ? g.attributes.position.count : 0); tr += (c / 3) * (m.isInstancedMesh ? m.count : 1); } });
      out.push([i, o.type, o.name || '', o.visible, !!o.castShadow, n, Math.round(tr)]);
    });
    return out;
  };
  T.hideTop = function (idx, v) { scene.children[idx].visible = v; };

  // ====================== režisér záběrů ======================
  // Záběr (spec) = {tod, seed, warm, ops:[{t,op,...}], cam:{keys:[[t,ex,ez,eh,lx,lz,lh,fov],...], anchor, rot, ease}, trees}
  // ops se provádějí v čase t (s, vůči začátku záběru; t<0 = v předehře, která se jen simuluje bez renderu).
  T.mine = []; T.sched = []; T.grp = {}; T.shot = null; T.local = 0; T.simT = 0;
  var SIMDT = 1 / 30;
  T.spawnU = function (type, team, x, z, face, fs, g) {
    var e = spawn(type, team, x, z); e.face = face || 0; e.mesh.rotation.y = e.face; if (fs) e.fs = fs;
    T.mine.push(e); if (g) { (T.grp[g] = T.grp[g] || []).push(e); } return e;
  };
  function leader(g) { var a = T.grp[g] || []; for (var i = 0; i < a.length; i++) if (!a[i].dead) return a[i]; return null; }
  T.leader = leader;
  function bldNearest(x, z) { var bs = null, bd = 1e9; BINFO.forEach(function (b) { if (b.dead) return; var d = Math.hypot(b.x - x, b.z - z); if (d < bd) { bd = d; bs = b; } }); return bs; }
  var OPS = {
    unit: function (o) {   // {type,team,x,z,face,fs,g,order:[mode,x,z]}
      var e = T.spawnU(o.type, o.team, o.x, o.z, o.face, o.fs, o.g);
      if (o.order) e.order = {type: o.order[0], x: o.order[1], z: o.order[2]};
      if (o.alt) e.alt = o.alt;
      return e;
    },
    line: function (o) {   // řada jednotek: {type,team,a:[x,z],b:[x,z],n,g,order:[mode,dx,dz],fs,types:[...]} (order = posun cíle od startu)
      var dx = o.b[0] - o.a[0], dz = o.b[1] - o.a[1], L = Math.hypot(dx, dz) || 1, face = Math.atan2(dx, dz);
      for (var i = 0; i < o.n; i++) {
        var u = o.n > 1 ? i / (o.n - 1) : 0, x = o.a[0] + dx * u + (o.jit ? Math.sin(i * 12.9) * o.jit : 0), z = o.a[1] + dz * u + (o.jit ? Math.cos(i * 7.3) * o.jit : 0);
        var ty = o.types ? o.types[i % o.types.length] : o.type;
        var e = T.spawnU(ty, o.team, x, z, o.face != null ? o.face : face, o.fs, o.g);
        if (o.order) e.order = {type: o.order[0], x: x + o.order[1], z: z + o.order[2]};
      }
    },
    order: function (o) {  // {g, mode, x, z}  všem v skupině
      (T.grp[o.g] || []).forEach(function (e) { if (!e.dead) { e.order = {type: o.mode, x: o.x, z: o.z}; e.target = null; e.path = null; e.goal = null; } });
    },
    boom: function (o) { boom(o.x, o.z, o.y || 1, o.size || 8, o.col || 0xffb347); if (o.shake) shake = Math.max(shake, o.shake); },
    dmg: function (o) { var b = bldNearest(o.x, o.z); if (b) osmDamage(b, o.amt); },
    cast: function (o) { heroCast(0, o.i, o.x, o.z); },
    hero: function (o) {   // velitel pražského odboje s naučenými dovednostmi
      HERO[0].rec = true; var h = T.spawnU('hero', 0, o.x, o.z, o.face || 0, o.fs, o.g || 'hero');
      heroXP(0, 99999); ['A1', 'A2', 'A3', 'A4', 'B1', 'C1'].forEach(function (id) { treeLearn(0, id); }); heroGear(0, 1); heroGear(0, 2);
      HERO[0].cd = [0, 0, 0]; if (o.order) h.order = {type: o.order[0], x: o.order[1], z: o.order[2]};
    },
    worm: function (o) {   // červ vyleze v bodě
      worm.tx = o.x; worm.tz = o.z; worm.warn = .001; worm.ring.visible = true; worm.ring.position.set(o.x, H(o.x, o.z) + 1, o.z); nextWorm = 1e9; if (o.life) worm.life = o.life;
    },
    wormlife: function (o) { worm.life = o.life; },
    shake: function (o) { shake = Math.max(shake, o.v); },
    kill: function (o) { (T.grp[o.g] || []).forEach(function (e) { if (!e.dead && Math.hypot(e.x - o.x, e.z - o.z) < o.r) kill(e); }); },
    dmgu: function (o) { (T.grp[o.g] || []).forEach(function (e) { if (!e.dead) damage(e, o.amt, null); }); },
    atk: function (o) {    // jednotky skupiny g zaútočí na nejbližší nepřátelskou jednotku (team) v dosahu R od x,z
      (T.grp[o.g] || []).forEach(function (e) { if (e.dead) return; var best = null, bd = 1e9; ents.forEach(function (t) { if (t.dead || t.team === e.team || t.b || t.def.air) return; var d = Math.hypot(t.x - e.x, t.z - e.z); if (d < bd) { bd = d; best = t; } }); if (best) { e.order = {type: 'attack', target: best}; e.target = best; } });
    }
  };
  T.ops = OPS;
  function runSched(upto) {
    var s = T.sched;
    while (s.length && s[0].t <= upto + 1e-9) { var o = s.shift(); if (OPS[o.op]) OPS[o.op](o); else console.error('trailer: neznámá operace', o.op); }
  }
  T.purge = function () {
    T.mine.forEach(function (e) { if (e.dead) return; e.dead = true; scene.remove(e.mesh); ugFree(e.mesh); if (e.b) markDyn(e, -1); });
    T.mine = []; T.grp = {}; T.sched = [];
    FIR.clear(); SMK.clear(); clearDecals(); wrecksClear(); corpsesClear();
    shots.forEach(function (s) { scene.remove(s.m); }); shots.length = 0;
    fx.forEach(function (f) { scene.remove(f.o); }); fx.length = 0;
    if (typeof HFX !== 'undefined') HFX.length = 0;
    worm.on = false; worm.warn = 0; worm.grp.visible = false; worm.ring.visible = false; nextWorm = 1e9;
    shake = 0; T.free = null;
  };
  T.simulate = function (t0, t1) {   // bez renderu: jen logika hry (předehra)
    for (var t = t0; t < t1 - 1e-9; t += SIMDT) { runSched(t); time += SIMDT; update(SIMDT); updateFx(SIMDT); }
  };
  T.startShot = function (spec) {
    T.purge(); window.__seed(spec.seed);
    var warm = spec.warm || 0;
    time = spec.tod - warm; aiT = -1e12;
    T.sched = spec.ops.slice().sort(function (a, b) { return a.t - b.t; });
    T.shot = spec; T.hideTrees(spec.trees || 'all'); T.nofire = !!spec.nofire; T.tilt = spec.tilt || 0; T.cleanSectors();
    T.simulate(-warm, 0);
    time = spec.tod;
    if (!spec.cam.anchor) for (var tc = 0; tc <= spec.dur + 1e-6; tc += 1 / 15) {   // statická kamera: kontrola celé dráhy předem
      var cc = T.camAt(tc), cy = H(cc.e[0], cc.e[1]) + Math.max(cc.e[2], 1.6);
      if (T.inBld(cc.e[0], cy, cc.e[1], 1.5)) T.warns.push([spec.id, Math.round(tc * 100) / 100, 'oko v budově (předkontrola)']);
    }
    envFrame(.001);
  };
  // --- kamera: Catmull-Rom (hermite) přes klíče, relativně ke vůdci skupiny (anchor) a natočení rot ---
  function herm(p0, p1, m0, m1, u, dt) { var u2 = u * u, u3 = u2 * u; return (2 * u3 - 3 * u2 + 1) * p0 + (u3 - 2 * u2 + u) * dt * m0 + (-2 * u3 + 3 * u2) * p1 + (u3 - u2) * dt * m1; }
  T.camAt = function (t) {
    var C = T.shot.cam, K = C.keys, n = K.length, i = 0;
    if (t <= K[0][0]) { i = 0; t = K[0][0]; } else if (t >= K[n - 1][0]) { i = n - 2; t = K[n - 1][0]; } else { while (K[i + 1][0] < t) i++; }
    var a = K[i], b = K[i + 1], dt = b[0] - a[0], u = (t - a[0]) / dt;
    var ez = C.ease == null ? .3 : C.ease; u = u + (u * u * (3 - 2 * u) - u) * ez;
    var out = [];
    for (var c = 1; c <= 7; c++) {
      var m0, m1;
      m0 = i > 0 ? (b[c] - K[i - 1][c]) / (b[0] - K[i - 1][0]) : (b[c] - a[c]) / dt;
      m1 = i + 2 < n ? (K[i + 2][c] - a[c]) / (K[i + 2][0] - a[0]) : (b[c] - a[c]) / dt;
      out.push(herm(a[c], b[c], m0, m1, u, dt));
    }
    var ax = 0, az = 0, f = 0, r = C.rot || 0;
    if (C.anchor) { var L = leader(C.anchor); if (L) { ax = L.x; az = L.z; C._ax = ax; C._az = az; } else { ax = C._ax || 0; az = C._az || 0; } }
    // offset (side, fwd) -> svět
    function rel(sx, fz) { return C.anchor ? [ax + sx * Math.cos(r) + fz * Math.sin(r), az - sx * Math.sin(r) + fz * Math.cos(r)] : [sx, fz]; }
    var E = rel(out[0], out[1]), Lk = rel(out[3], out[4]);
    return {e: [E[0], E[1], out[2]], l: [Lk[0], Lk[1], out[5]], fov: out[6]};
  };
  // jeden snímek záběru v lokálním čase t (s) a globálním tg
  T.fr = function (dt, tg, t, quality) {
    T.local = t; runSched(t);
    var c = T.camAt(t); c.n = tg * 30; T.free = c;
    var ey = H(c.e[0], c.e[1]) + Math.max(c.e[2], 1.6);
    if (T.inBld(c.e[0], ey, c.e[1], 1.5)) T.warns.push([T.shot.id, Math.round(t * 100) / 100, 'oko v budově']);
    return T.frame(dt, tg, quality);
  };
  T.warns = [];
  T.inBld = function (x, y, z, pad) {   // je bod (x,y,z) uvnitř budovy (půdorys + rezerva pad, výška střechy)?
    var hit = false;
    bldNear(x, z, 12 + pad, function (b) { if (hit || b.dead) return; if (y < b.top + pad && y > b.base - 1 && pipPad(x, z, b.p, pad)) hit = true; });
    return hit;
  };
  function pipPad(x, z, p, pad) { if (pip(x, z, p)) return true; if (!pad) return false; for (var i = 0; i < p.length; i++) { var a = p[i], b = p[(i + 1) % p.length], dx = b[0] - a[0], dz = b[1] - a[1], L2 = dx * dx + dz * dz || 1, u = Math.max(0, Math.min(1, ((x - a[0]) * dx + (z - a[1]) * dz) / L2)); if (Math.hypot(x - a[0] - dx * u, z - a[1] - dz * u) < pad) return true; } return false; }
  // stromy: 'all' | 'noshadow' | 'none' (úspora času renderu v záběrech, kde stromy nejsou vidět)
  var TREEM = null;
  T.treeInfo = function () { return TREEM ? TREEM.map(function (o) { return [o.count, o.castShadow]; }) : null; };
  T.hideTrees = function (mode) {
    if (!TREEM) { TREEM = []; scene.children.forEach(function (o) { if (o.isInstancedMesh && o.count > 500) { o.__cs0 = o.castShadow; TREEM.push(o); } }); }
    TREEM.forEach(function (o) { o.visible = mode !== 'none'; o.castShadow = mode === 'all' ? o.__cs0 : false; });
  };

  // diagnostika: počty volání efektů za snímek
  T.cnt = {flashLight: 0, flash: 0, boom: 0, puff: 0, shockwave: 0};
  (function () {
    var fl = flashLight; flashLight = function () { T.cnt.flashLight++; return fl.apply(this, arguments); };
    var f0 = flash; flash = function () { T.cnt.flash++; return f0.apply(this, arguments); };
    var b0 = boom; boom = function () { T.cnt.boom++; return b0.apply(this, arguments); };
    var sw = shockwave; shockwave = function () { T.cnt.shockwave++; return sw.apply(this, arguments); };
  })();
  T.fxInfo = function () { var c = T.cnt; T.cnt = {flashLight: 0, flash: 0, boom: 0, puff: 0, shockwave: 0}; return {fir: FIR.n, smk: SMK.n, c: c, fps: 0}; };

  // --- klidný vzhled: bez ostření/rozmazání podle vzdálenosti, bez ohně v záběrech (bloom z jednotlivých jisker v úvodu blikal), bez barev a vlajek sektorů ---
  T.tilt = 0; T.nofire = false;
  (function () {
    var vf = visFrame; visFrame = function (r) { vf(r); if (gradePass) gradePass.uniforms.uTilt.value = T.tilt; };
    var fa = FIR.add; FIR.add = function () { if (!T.nofire) return fa.apply(FIR, arguments); };
  })();
  T.cleanSectors = function () {
    paintOwn = function () {}; if (ownData) { ownData.fill(0); ownTex.needsUpdate = true; }
    SECTORS.forEach(function (S) { S.flag.visible = false; S.ring.visible = false; });
  };
  T.ents = function () { return ents; };
  return T;
})();
