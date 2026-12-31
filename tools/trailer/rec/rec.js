// Záznamník traileru v prohlížeči (tools/trailer/rec). Vkládá ho build_rec.py do testovací kopie _rec.html (hra se nemění).
// Stejný záběr = stejný obraz jako tools/trailer/capture.py --render: kamera (cam_at), prostředí (apply_env, FIX_JS), akce v bitvě
// (run_action, sim_to) a virtuální čas (VT_JS) jsou port z capture.py; řetězce JS z capture.py dodává build_rec.py ve window.__RECCAP.
// Snímek: __pump(1000/30) vykreslí jeden snímek hry, ve stejné úloze se canvas zkopíruje (bez preserveDrawingBuffer), pak WebP q 0,95
// a zápis přes File System Access API (<složka>/<id>/f_00000.webp + meta.json {fps,w,h,n,done}). Pořadí volání viz build_rec.py.
'use strict';
window.__rec = (function () {
  var C = window.__RECCAP, FPS = 30;
  var R = {sink: 'fsa', dir: null, dlHave: {}, dlMeta: {}, quality: .95, cfg: null, seed: C.seed, status: null, last: null,
    stopReq: false, busy: false, hidden: false, maxFrameMs: 900000, maxPumps: 80, pumpLog: [], onframe: null, ver: 1};
  var WH = null, cur = null, cx = null, acc = null, ax = null;
  document.addEventListener('visibilitychange', function () { if (document.visibilityState !== 'visible') R.hidden = true; });
  window.addEventListener('blur', function () { R.blurred = true; });

  function err(m) { return new Error('__rec: ' + m); }
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms || 0); }); }
  function real() { return window.__vt.real(); }
  function chkVis() { if (document.visibilityState !== 'visible' || R.hidden) throw err('karta není aktivní (okno Chromu musí být vidět a karta vpředu)'); }

  // ---------- velikost rendereru ----------
  function applySize() {
    var w = WH[0], h = WH[1], cv = renderer.domElement;
    if (cv.width !== w || cv.height !== h || renderer.getPixelRatio() !== 1) { renderer.setPixelRatio(1); renderer.setSize(w, h, false); }
    camera.aspect = w / h; camera.updateProjectionMatrix();
    if (composer && (composer.renderTarget1.width !== w || composer.renderTarget1.height !== h || composer._pixelRatio !== 1)) { composer.setPixelRatio(1); composer.setSize(w, h); }
    var s = Math.min(innerWidth / w, innerHeight / h);   // na obrazovce jen zmenšený náhled, buffer má přesně w×h
    cv.style.width = Math.floor(w * s) + 'px'; cv.style.height = Math.floor(h * s) + 'px';
  }
  var resizeHooked = false;
  R.size = function (w, h) {
    WH = [w | 0, h | 0];
    if (!resizeHooked) {
      resizeHooked = true;
      window.addEventListener('resize', function () { if (WH) applySize(); });   // po resize() hry
      var ip = initPost;   // hra staví composer líně (i uprostřed snímku) podle velikosti okna: hned po něm přesná velikost
      initPost = function () { var r = ip.apply(this, arguments); if (WH) applySize(); return r; };
    }
    applySize();
    var cv = renderer.domElement;
    return [cv.width, cv.height];
  };
  function chkSize() {
    var cv = renderer.domElement;
    if (!WH || cv.width !== WH[0] || cv.height !== WH[1]) throw err('canvas má ' + cv.width + '×' + cv.height + ' místo ' + (WH ? WH[0] + '×' + WH[1] : '?'));
    if (composer && (composer.renderTarget1.width !== WH[0] || composer.renderTarget1.height !== WH[1])) throw err('composer má ' + composer.renderTarget1.width + '×' + composer.renderTarget1.height);
  }

  // ---------- složka (File System Access API), handle se pamatuje v IndexedDB ----------
  function idb(fn) {
    return new Promise(function (res, rej) {
      var o = indexedDB.open('pp_rec', 1);
      o.onupgradeneeded = function () { o.result.createObjectStore('h'); };
      o.onerror = function () { rej(o.error); };
      o.onsuccess = function () { var tx = o.result.transaction('h', 'readwrite'), st = tx.objectStore('h'), q = fn(st); tx.oncomplete = function () { res(q && q.result); }; tx.onerror = function () { rej(tx.error); }; };
    });
  }
  R.pick = async function () {   // potřebuje gesto uživatele (klik), otevře systémový dialog
    if (!window.showDirectoryPicker) throw err('prohlížeč neumí File System Access API (Chrome/Edge na http://127.0.0.1)');
    R.dir = await window.showDirectoryPicker({id: 'pp-trailer', mode: 'readwrite'});
    try { await idb(function (s) { return s.put(R.dir, 'dir'); }); } catch (e) { console.warn('__rec: handle složky se neuložil', e); }
    R.sink = 'fsa';
    return R.dir.name;
  };
  R.restore = async function (ask) {   // po přenačtení: složka z IndexedDB; ask=true požádá o povolení (to taky potřebuje gesto)
    var h = await idb(function (s) { return s.get('dir'); });
    if (!h) return 'žádná';
    var p = await h.queryPermission({mode: 'readwrite'});
    if (p !== 'granted' && ask) p = await h.requestPermission({mode: 'readwrite'});
    if (p === 'granted') { R.dir = h; R.sink = 'fsa'; return h.name; }
    return p;
  };
  async function sub(id) { return R.dir.getDirectoryHandle(id, {create: true}); }
  async function writeFile(id, name, blob) {
    if (R.sink === 'null') { R.nullBytes = (R.nullBytes || 0) + blob.size; return; }   // měření rychlosti bez zápisu
    if (R.sink === 'download') {   // jen pro test v pp-dev (Playwright zachytí stažení)
      var u = URL.createObjectURL(blob), a = document.createElement('a');
      a.href = u; a.download = id + '__' + name; document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(u); }, 120000);
      return;
    }
    var d = await sub(id), fh = await d.getFileHandle(name, {create: true}), w = await fh.createWritable();
    await w.write(blob); await w.close();
  }
  async function listNames(id) {
    var s = new Set();
    if (R.sink === 'null') return s;
    if (R.sink === 'download') { (R.dlHave[id] || []).forEach(function (n) { s.add(n); }); return s; }
    var d;
    try { d = await R.dir.getDirectoryHandle(id); } catch (e) { return s; }
    for await (var en of d.entries()) { if (en[1].kind !== 'file' || !/\.webp$/.test(en[0])) continue; var f = await en[1].getFile(); if (f.size > 0) s.add(en[0]); }
    return s;
  }
  async function readMeta(id) {
    if (R.sink === 'null') return null;
    if (R.sink === 'download') return R.dlMeta[id] || null;
    try { var d = await R.dir.getDirectoryHandle(id), f = await (await d.getFileHandle('meta.json')).getFile(); return JSON.parse(await f.text()); } catch (e) { return null; }
  }
  function writeMeta(id, m) { return writeFile(id, 'meta.json', new Blob([JSON.stringify(m, null, 1)], {type: 'application/json'})); }

  // ---------- scény (jako capture.open_scene) ----------
  R.load = async function (path) {   // sada záběrů: tools/trailer/shots.json nebo tools/trailer/reels/<x>.json (reel bez scén dostane scény z shots.json)
    var get = async function (p) { var r = await fetch(p, {cache: 'no-store'}); if (!r.ok) throw err('nelze načíst ' + p); return r.json(); };
    var base = await get('tools/trailer/shots.json'), cfg = path && !/shots\.json$/.test(path) ? await get(path) : base;
    cfg.scenes = Object.assign({}, base.scenes, cfg.scenes || {});
    R.cfg = cfg;
    return cfg.shots.map(function (s) { return s.id; });
  };
  function sceneOf(sc) { if (typeof sc === 'string') { if (!R.cfg || !R.cfg.scenes[sc]) throw err('neznámá scéna ' + sc + ' (nejdřív __rec.load)'); return R.cfg.scenes[sc]; } return sc; }
  R.spec = function (id) { var s = R.cfg && R.cfg.shots.find(function (q) { return q.id === id; }); if (!s) throw err('záběr ' + id + ' není v načtené sadě'); return JSON.parse(JSON.stringify(s)); };
  var MIS_WINS = {klasik: [0, 0], zbraslav: [-1100, 900], chuchle: [-1200, -1300], libus: [1500, -1200], brezany: [1500, 1500]};
  function pageWin(w) { return [Math.floor(legP(LEGX.x, w[0], w[1]) / 8 + .5) * 8, Math.floor(legP(LEGX.z, w[0], w[1]) / 8 + .5) * 8, w[2]]; }   // smoke.page_win
  R.url = function (sc) {
    sc = sceneOf(sc);
    var k = sc.kind, h = '', b;
    if (k === 'mission') {
      b = {fac: 'pra', mis: '0', nen: '1', diff: 'normal', mis2: sc.mis, auto: 1};
      if (sc.win) { var wl = typeof sc.win === 'string' ? MIS_WINS[sc.win] : sc.win; b.win = pageWin([wl[0], wl[1], sc.hw || 2000]); }
      h = '#boot=' + encodeURIComponent(JSON.stringify(b));
    } else if (k === 'skirmish') {
      b = {fac: 'pra', mis: '0', nen: '1', diff: 'normal', win: sc.win, ws: 'vlastni'};
      if ('flood' in sc) b.flood = sc.flood;
      h = '#boot=' + encodeURIComponent(JSON.stringify(b));
    } else if (k === 'mapa') h = '#mapa';
    else if (k === 'strateg') h = '#mapa&tazeni';
    else throw err('neznámý druh scény ' + k);
    return location.pathname + '?q=' + (sc.q || 'high') + '&n=' + Math.floor(real()) + h;   // jiný dotaz = stránka se opravdu načte znovu
  };
  R.go = function (sc) { location.href = R.url(sc); };   // přenačte stránku; pak znovu restore() a open(sc)
  async function until(fn, s, what) { var t0 = real(); while (!fn()) { if (real() - t0 > s * 1000) throw err('nesplněno do ' + s + ' s: ' + what); await sleep(250); } }
  function safe(fn) { return function () { try { return !!fn(); } catch (e) { return false; } }; }
  R.open = async function (sc) {
    sc = sceneOf(sc);
    var k = sc.kind, g = function () { return window.__game; };
    if (k === 'mission') await until(safe(function () { return g() && g().state === 'play' && g().mis; }), 900, 'mise běží');
    else if (k === 'skirmish') {
      await until(safe(function () { return document.getElementById('go').disabled === false; }), 900, 'tlačítko Začít bitvu');
      window.__seed(R.seed); window.__simSeed = R.seed; document.querySelector('#mnav [data-tab=skirm]').click(); document.getElementById('go').click();
      await until(safe(function () { return g() && g().state === 'play'; }), 900, 'bitva běží');
    } else if (k === 'mapa') await until(safe(function () { return window.__w2 && window.__w2.on && window.__w2.ready && window.__w2b && window.__w2b.layer; }), 900, 'Mapa Prahy');
    else await until(safe(function () { return window.__strateg && window.__strateg.on && window.__strateg.tex(); }), 900, 'mapa tažení');
    g().paused = true;
    var st = document.createElement('style'); st.textContent = C.cine; document.head.appendChild(st);
    document.body.classList.add('cine');
    C.fc();
    R.scene = sc;
    return k;
  };
  function isBattle() { var sc = R.scene; if (!sc) throw err('nejdřív __rec.open(scéna)'); return sc.kind === 'mission' || sc.kind === 'skirmish'; }

  // ---------- virtuální čas (VT_ON z capture.py) ----------
  R.activate = async function () {
    var v = window.__vt; if (v.on) return;
    chkVis();
    v.t = v.real(); v.d = Date.now() - v.t; v.on = true; v.gate = true;
    await new Promise(function (r) { v.raf(function () { v.raf(function () { v.raf(r); }); }); });
  };

  // ---------- prostředí a akce (capture.apply_env, run_action) ----------
  function applyEnv(e, hideStar) {
    var w = window.__wx2; window.__ppHideStar = !!hideStar; window.__ppEnv = e;
    if (e.doy !== undefined) w.doy(e.doy); if (e.tod !== undefined) w.tod(e.tod); if (e.fog) w.fog(e.fog[0], e.fog[1]);
    if (e.sand !== undefined) { WX.k = WX.target = e.sand; } if (e.rain !== undefined) { WX.r = WX.rt = e.rain; }
    if (e.dry !== undefined) { WX.dr = WX.dt = e.dry; }
  }
  function code(tab, c) { var f = C[tab][c]; if (!f) throw err('kód záběru není předkompilovaný (spusť znovu tools/trailer/rec/build_rec.py): ' + String(c).slice(0, 80)); return f; }
  function runAction(a) {
    var op = a.op, g = window.__game;
    if (op === 'js') code('js', a.code)();
    else if (op === 'amove') {
      var ox = g.WOX || 0, oz = g.WOZ || 0;
      var ids = g.ents.filter(function (e) { return !e.dead && e.team === a.team && !e.b && e.type !== 'harv' && (!a.types || a.types.includes(e.type)); }).map(function (e) { return e.id; });
      var x = a.leg ? misLX(a.leg[0], a.leg[1]) : a.x - ox, z = a.leg ? misLZ(a.leg[0], a.leg[1]) : a.z - oz;
      g.issueCmd({c: a.cmd || 'am', ids: ids, x: x, z: z});
    } else if (op === 'worm') {
      var w = g.worm, ox2 = g.WOX || 0, oz2 = g.WOZ || 0, wx = a.x - ox2, wz = a.z - oz2;
      if (a.x === undefined) {
        var hq = g.ents.find(function (e) { return !e.dead && e.team === 0 && e.type === 'hq'; }) || g.ents.find(function (e) { return !e.dead && e.team === 0; }),
          hs = g.ents.filter(function (e) { return !e.dead && e.type === 'hq'; }), best = null;
        var open = function (x, z) { for (var r = 8; r <= 110; r += 17) for (var k = 0; k < 12; k++) { var t = k * .5236; if (!g.walkable(x + Math.cos(t) * r, z + Math.sin(t) * r)) return false; } return true; };
        for (var RR = (a.rmin || 500); RR <= 3000 && !best; RR += 100) for (var t = 0; t < 6.28 && !best; t += .17) {
          var X = hq.x + Math.cos(t) * RR, Z = hq.z + Math.sin(t) * RR;
          if (Math.abs(X) < g.HALF - 300 && Math.abs(Z) < g.HALF - 300 && hs.every(function (h) { return Math.hypot(h.x - X, h.z - Z) > 450; }) && open(X, Z)) best = [X, Z];
        }
        if (best) { wx = best[0]; wz = best[1]; }
      }
      (a.bait || []).forEach(function (b) { g.spawn(b[0], b[1], wx + b[2], wz + b[3]); }); w.tx = wx; w.tz = wz; w.warn = a.warn || .05;
    } else if (op === 'flood') { for (var i = 0; i < a.n; i++) g.issueCmd({c: 'fw'}); }
    else if (op === 'setsel') { /* nic, jako capture.py */ }
    else throw err('neznámá akce ' + op);
  }
  function simAdv(st, t, battle) {
    var n = Math.round((t - st.t) * FPS);
    if (n > 0 && battle) { while (n > 0) { var k = Math.min(n, 300); window.__game.step(1 / 30, k); n -= k; } }
    if (n > 0 || !battle) st.t = Math.max(st.t, t); else st.t = t;
  }
  function simTo(st, t, acts, battle) {
    for (;;) {
      var nxt = acts.filter(function (a) { return !a._done && a.t <= t; });
      if (!nxt.length) break;
      var a = nxt.reduce(function (p, q) { return q.t < p.t ? q : p; });
      simAdv(st, a.t, battle); runAction(a); a._done = true;
    }
    simAdv(st, t, battle);
  }
  function prepShot(shot, battle) {
    var st = {t: -(shot.warm || 0)}, acts = (shot.actions || []).map(function (a) { return Object.assign({}, a); });
    if (shot.warm && battle) simTo(st, 0, acts, battle);
    if (shot.until && battle) {
      acts.forEach(function (a) { if (a.t <= 0) { runAction(a); a._done = true; } });
      var u = code('ex', shot.until), m = Math.floor((shot.until_max == null ? 90 : shot.until_max) * 2);
      for (var i = 0; i < m; i++) { if (u()) break; window.__game.step(1 / 30, 15); }
      st.t = 0;
    }
    return {st: st, acts: acts};
  }
  async function waitGlb() {
    var ok = function () { var a = function (o) { return Object.values(o || {}).every(function (v) { return v !== 'loading'; }); }; return a(window.__natGlb) && a(window.__envGlb) && (!window.__unitGlb || a(window.__unitGlb)); };
    await until(ok, 300, 'GLB modely');
  }

  // ---------- kamera (capture.ease, cam_at) ----------
  function ease(u, kind) { return kind === 'inout' ? u * u * (3 - 2 * u) : u; }
  function camAt(K, t, kind) {
    if (t <= K[0].t) return K[0];
    for (var i = 0; i < K.length - 1; i++) {
      var a = K[i], b = K[i + 1];
      if (t <= b.t) {
        var u = ease((t - a.t) / Math.max(1e-6, b.t - a.t), kind), L = function (x, y) { return [0, 1, 2].map(function (j) { return x[j] + (y[j] - x[j]) * u; }); };
        var fa = 'fov' in a ? a.fov : 40, fb = 'fov' in b ? b.fov : 40, ra = 'roll' in a ? a.roll : 0, rb = 'roll' in b ? b.roll : 0;
        return {p: L(a.p, b.p), l: L(a.l, b.l), fov: fa + (fb - fa) * u, roll: ra + (rb - ra) * u};
      }
    }
    return K[K.length - 1];
  }
  R.camAt = camAt;

  // ---------- jeden snímek (VFRAME_JS + vframe_wait) ----------
  function vframePre(extra) {
    C.fix();
    if (typeof worm !== 'undefined' && worm.on && typeof wormVis === 'function') wormVis(1 / 30, WV.bd === undefined ? 1e9 : WV.bd);
    scene.traverse(function (o) { if (o.isMesh && o.geometry && (o.geometry.type === 'RingGeometry')) o.visible = false; });
    if (typeof ZON !== 'undefined' && ZON.mesh) ZON.mesh.material.visible = false; if (typeof RSVIS !== 'undefined' && RSVIS) RSVIS.forEach(function (m) { if (m) m.material.visible = false; });
    if (extra) extra();
  }
  function ensureCanvases() {
    var w = WH[0], h = WH[1];
    if (!cur || cur.width !== w || cur.height !== h) {
      cur = document.createElement('canvas'); cur.width = w; cur.height = h; cx = cur.getContext('2d', {alpha: false});
      acc = document.createElement('canvas'); acc.width = w; acc.height = h; ax = acc.getContext('2d', {alpha: false});
    }
  }
  function pumpCopy(dt, copy) {   // vykreslení a kopie canvasu ve stejné úloze (buffer WebGL se po složení stránky maže)
    window.__pump(dt);
    if (copy) { cx.globalAlpha = 1; cx.drawImage(renderer.domElement, 0, 0); }
  }
  function idle() { return !window.__w2 || !window.__w2.ready || window.__w2.idle(); }
  async function vwait(dt, copy) {
    pumpCopy(dt, copy);
    var k = 1;   // jako capture.vframe_wait: nejvýš 80 dalších snímků bez posunu času, dokud se nedočtou dlaždice Mapy Prahy
    for (var j = 0; j < R.maxPumps; j++) {
      await sleep(j < 3 ? 0 : 15);
      if (idle()) break;
      pumpCopy(0, copy); k++;
    }
    return k;
  }
  function blob(cv) { return new Promise(function (r, j) { cv.toBlob(function (b) { if (b && b.size > 0) r(b); else j(err('toBlob vrátil prázdný snímek')); }, 'image/webp', R.quality); }); }
  function pad(i) { return ('0000' + i).slice(-5); }

  // ---------- záběr ----------
  // spec: záběr ve formátu shots.json; opt: {w,h (1920), aspect ('1x1': klíč cam_1x1, jinak cam), mb, shutter, pre, post, limit, hide_star}
  R.shot = async function (spec, opt) {
    if (R.busy) throw err('záznam už běží');
    R.busy = true; R.stopReq = false;
    try { return await shotRun(spec, opt || {}); } finally { R.busy = false; }
  };
  R.resume = async function (id, opt) {   // naváže od posledního zapsaného snímku (po přenačtení: restore + open + resume)
    var m = await readMeta(id);
    if (!m || !m.spec) throw err('záběr ' + id + ' nemá meta.json se zadáním');
    if (m.done) return {frames: 0, skipped: m.n, n: m.n, done: true, ms_per_frame: m.ms_per_frame || 0};
    return R.shot(m.spec, Object.assign({}, m.opt || {}, opt || {}, {resume: true}));
  };
  R.stop = function () { R.stopReq = true; };
  async function shotRun(spec, o) {
    var cfg = R.cfg || {}, id = spec.id;
    if (!id) throw err('záběr nemá id');
    if (R.sink === 'fsa' && !R.dir) throw err('nejdřív __rec.pick() (gesto uživatele) nebo __rec.restore()');
    if (!/^[\w.-]+$/.test(id)) throw err('nevhodné id záběru ' + id);
    var battle = isBattle();
    R.hidden = document.visibilityState !== 'visible'; chkVis();
    var W = o.w || 1920, Hh = o.h || 1920;
    R.size(W, Hh); chkSize(); ensureCanvases();
    var have = o.resume ? await listNames(id) : new Set();
    var D = spec.dur, n = Math.round(D * FPS);
    if (o.limit != null) n = Math.min(n, o.limit);
    var pre = o.pre || 0, post = o.post || 0;
    var N = Math.max(1, Math.floor(spec.mb != null ? spec.mb : (o.mb != null ? o.mb : (cfg.mb || 1))));
    var sh = +(spec.shutter != null ? spec.shutter : (o.shutter != null ? o.shutter : (cfg.shutter != null ? cfg.shutter : .5)));
    var hideStar = spec.hide_star != null ? spec.hide_star : (o.hide_star != null ? o.hide_star : !!cfg.hide_star);
    var kfs = spec['cam_' + (o.aspect || '1x1')] || spec.cam, easeK = spec.ease || 'inout';
    var opt = {w: W, h: Hh, aspect: o.aspect || '1x1', mb: N, shutter: sh, pre: pre, post: post, limit: o.limit, hide_star: hideStar};
    var meta = {fps: FPS, w: W, h: Hh, n: n, pre: pre, post: post, done: false, id: id, spec: spec, opt: opt, seed: R.seed, ver: R.ver};
    if (!o.resume || !(await readMeta(id))) await writeMeta(id, meta);
    (spec.setup || []).forEach(function (fn) { runAction(Object.assign({}, fn, {t: 0})); });
    applyEnv(spec.env || {}, hideStar);
    if (battle) await waitGlb();
    await R.activate();
    var P = prepShot(spec, battle), st = P.st, acts = P.acts;
    if (typeof worm !== 'undefined' && worm.on && typeof wormVis === 'function') { for (var q = 0; q < 45; q++) wormVis(1 / 30, WV.bd === undefined ? 1e9 : WV.bd); }
    var d = spec.dof;
    if (d && !C.dof()) { console.warn('__rec: hloubku ostrosti nelze zapnout (composer neběží)'); d = null; }
    if (d || window.__dofSet) window.__dofSet(d || null);
    applySize(); chkSize();   // initPost (DOF) staví composer podle velikosti okna
    var extra = spec.hide_js ? code('js', spec.hide_js) : null;
    var rel = {rel: spec.rel || null, hd: !!spec.hd, aim: spec.aim || null, aimw: spec.aimw || null, safe: spec.safe === undefined ? true : spec.safe};
    var written = 0, skipped = 0, tR = 0, tE = 0, tW = 0, pumps = 0, T0 = real(); R.pumpLog = []; R.frameMs = [];
    for (var i = -pre; i < n + post; i++) {
      var t = i / FPS, f0 = real();
      if (i >= 0) simTo(st, t, acts, battle);
      var name = i < 0 ? 'pre_' + (i + pre) + '.webp' : (i < n ? 'f_' + pad(i) + '.webp' : 'post_' + (i - n) + '.webp');
      var enc = !have.has(name), blur = N > 1 && i >= 0;
      chkVis(); chkSize();
      for (var k = 0; k < (blur ? N : 1); k++) {
        var off = blur ? sh * (N - 1 - k) / (N - 1) / FPS : 0, al = 1 - off * FPS;
        var c = Object.assign({}, camAt(kfs, Math.min(Math.max(t - off, 0), D), easeK), rel);
        if (blur && battle) interpFrame(al);
        C.setCam([c, true, al]);
        vframePre(extra);
        var pk = await vwait(1000 / 30 * (1 / (blur ? N : 1)), enc); pumps += pk; R.pumpLog.push(pk);
        if (enc) { ax.globalAlpha = k === 0 ? 1 : 1 / (k + 1); ax.drawImage(cur, 0, 0); }   // = PIL Image.blend(acc, im, 1/(k+1))
        if (!blur) break;
      }
      if (blur && battle) interpFrame(1);
      var f1 = real(); tR += f1 - f0; R.frameMs.push(Math.round(f1 - f0));
      chkVis();
      if (enc) {
        var b = await blob(acc), f2 = real(); tE += f2 - f1;
        chkVis();
        await writeFile(id, name, b); tW += real() - f2; written++;
      } else skipped++;
      if (real() - f0 > R.maxFrameMs) throw err('snímek trval ' + Math.round((real() - f0) / 1000) + ' s (škrcení prohlížeče?)');
      R.status = {id: id, i: i, n: n, written: written, skipped: skipped};
      if (R.onframe) R.onframe(i, name);
      if (R.stopReq) throw err('zastaveno (stop)');
    }
    var ms = real() - T0, res = {id: id, frames: written, skipped: skipped, n: n, w: W, h: Hh, ms_total: Math.round(ms),
      ms_per_frame: Math.round(ms / Math.max(1, written + skipped)), ms_render: Math.round(tR / Math.max(1, written + skipped)),
      ms_encode: written ? Math.round(tE / written) : 0, ms_write: written ? Math.round(tW / written) : 0, pumps: pumps, pump_log: R.pumpLog.join(','), render_ms_log: R.frameMs.join(','), done: true};
    meta.done = true; meta.ms_per_frame = res.ms_per_frame; meta.res = res;
    await writeMeta(id, meta);
    R.last = res;
    return res;
  }
  return R;
})();
