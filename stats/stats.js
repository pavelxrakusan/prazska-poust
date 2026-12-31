'use strict';
(function () {
  var API = 'https://prazskapoust.goatcounter.com/api/v0/';
  var KEY = 'pp_stats_key';
  var $ = function (id) { return document.getElementById(id); };
  var token = 0, period = 30, memTok = '';

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function clear(n) { while (n.firstChild) n.removeChild(n.firstChild); }
  function nf(n) { return (Number(n) || 0).toLocaleString('cs-CZ'); }
  function getKey() { if (memTok) return memTok; try { return localStorage.getItem(KEY) || ''; } catch (e) { return ''; } }
  function setKey(k) { try { if (k) localStorage.setItem(KEY, k); else localStorage.removeItem(KEY); } catch (e) { /* bez úložiště */ } }
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

  function showKeyForm(err) {
    $('board').hidden = true; $('keybox').hidden = false;
    var e = $('keyerr'); e.hidden = !err; e.textContent = err || '';
    if (err) $('direct').open = true;
    var pe = $('passerr'); pe.hidden = true; $('nokey').hidden = true;
  }
  function passMsg(t) { var pe = $('passerr'); pe.hidden = !t; pe.textContent = t || ''; $('nokey').hidden = true; }
  function showMsg(text, bad, retry) {
    var m = $('msg'); clear(m); m.hidden = false; m.className = 'msg' + (bad ? ' bad' : '');
    m.appendChild(document.createTextNode(text));
    if (retry) { var b = el('button', 'btn', 'Zkusit znovu'); b.type = 'button'; b.addEventListener('click', load); m.appendChild(b); }
    $('content').hidden = true;
  }

  // ---- API (klíč jen v hlavičce Authorization, nikdy v URL) ----
  function Fail(kind, status) { this.kind = kind; this.status = status; }
  // GoatCounter počítá do limitu 4/s i preflight OPTIONS a odpověď 429 může přijít bez CORS (= síťová chyba): zkus to znovu.
  function api(path, qs, key, n) {
    n = n || 0;
    return fetch(API + path + '?' + qs, { headers: { 'Authorization': 'Bearer ' + key, 'Accept': 'application/json' }, credentials: 'omit', referrerPolicy: 'no-referrer' })
      .catch(function () { if (n < 3) return null; throw new Fail('net'); })
      .then(function (r) {
        if (r === null) return sleep(1500).then(function () { return api(path, qs, key, n + 1); });
        if (r.status === 429) return sleep(1200).then(function () { return api(path, qs, key, n + 1); });
        if (r.status === 401 || r.status === 403) throw new Fail('auth', r.status);
        if (!r.ok) throw new Fail('http', r.status);
        return r.json().catch(function () { throw new Fail('http', 0); });
      });
  }
  function rng() {
    var now = new Date(), end = new Date(now.getTime());
    end.setUTCMinutes(0, 0, 0); end = new Date(end.getTime() + 3600e3);
    var start;
    if (period === 0) start = new Date(Date.UTC(2024, 0, 1));
    else start = new Date(now.getFullYear(), now.getMonth(), now.getDate() - (period - 1));
    var f = function (d) { return d.toISOString().replace(/\.\d+Z$/, 'Z'); };
    return 'start=' + encodeURIComponent(f(start)) + '&end=' + encodeURIComponent(f(end));
  }

  var PARTS = [
    ['total', 'stats/total', ''],
    ['hits', 'stats/hits', '&limit=15'],
    ['refs', 'stats/toprefs', '&limit=15'],
    ['camp', 'stats/campaigns', '&limit=15'],
    ['loc', 'stats/locations', '&limit=15'],
    ['br', 'stats/browsers', '&limit=10'],
    ['sys', 'stats/systems', '&limit=10'],
    ['size', 'stats/sizes', '&limit=10']
  ];

  function load() {
    var key = getKey();
    if (!key) { showKeyForm(''); return; }
    var my = ++token, q = rng(), out = {};
    $('keybox').hidden = true; $('board').hidden = false;
    markPeriod();
    showMsg('Načítám statistiky…', false, false);
    var chain = Promise.resolve();
    PARTS.forEach(function (p, i) {
      chain = chain.then(function () {
        if (my !== token) return null;
        return (i ? sleep(650) : Promise.resolve()).then(function () { return api(p[1], q + p[2], key); }).then(function (d) { out[p[0]] = d; });
      });
    });
    chain.then(function () {
      if (my !== token) return;
      render(out);
    }).catch(function (e) {
      if (my !== token) return;
      if (e && e.kind === 'auth') { setKey(''); memTok = ''; showKeyForm('GoatCounter klíč odmítl (chyba 401). Klíč v hesle nebo zadaný klíč je neplatný nebo nemá oprávnění „Read statistics“. Zadej ho znovu.'); }
      else if (e && e.kind === 'net') showMsg('Nepodařilo se spojit s GoatCounterem. Zkontroluj připojení k internetu.', true, true);
      else showMsg('GoatCounter vrátil neočekávanou odpověď' + (e && e.status ? ' (chyba ' + e.status + ')' : '') + '. Zkus to za chvíli.', true, true);
    });
  }

  // ---- vykreslení ----
  function arr(x) { return Array.isArray(x) ? x : []; }
  function render(d) {
    var total = (d.total && d.total.total) || 0;
    var days = arr(d.total && d.total.stats).map(function (s) { return { day: String(s.day || '').slice(0, 10), n: Number(s.daily) || 0 }; });
    var hits = arr(d.hits && d.hits.hits);
    var views = 0; hits.forEach(function (h) { views += Number(h.count) || 0; });
    if (!total && !views) { showMsg('V tomto období zatím nejsou žádná data. Zkus delší období.', false, false); return; }
    $('msg').hidden = true; $('content').hidden = false;
    $('k-vis').textContent = nf(total);
    $('k-views').textContent = nf(Math.max(views, total));
    var best = null; days.forEach(function (s) { if (!best || s.n > best.n) best = s; });
    $('k-best').textContent = best ? nf(best.n) : '–';
    $('k-bestd').textContent = best ? fmtDay(best.day) : '';
    chart(days);
    table('t-hits', hits.map(function (h) { return { name: h.title ? h.path + ' · ' + h.title : h.path, count: h.count }; }));
    table('t-refs', arr(d.refs && d.refs.stats).map(function (s) { return { name: s.name || '(přímý vstup)', count: s.count }; }));
    table('t-camp', arr(d.camp && d.camp.stats).map(function (s) { return { name: s.name || '(bez názvu)', count: s.count }; }));
    var dn = null; try { dn = new Intl.DisplayNames(['cs'], { type: 'region' }); } catch (e) { dn = null; }
    table('t-loc', arr(d.loc && d.loc.stats).map(function (s) {
      var nm = s.name || 'Neznámé';
      if (dn && /^[A-Za-z]{2}$/.test(s.id || '')) { try { nm = dn.of(String(s.id).toUpperCase()) || nm; } catch (e) { /* ponech */ } }
      return { name: nm, count: s.count };
    }));
    table('t-br', arr(d.br && d.br.stats).map(function (s) { return { name: s.name || 'Neznámé', count: s.count }; }));
    table('t-sys', arr(d.sys && d.sys.stats).map(function (s) { return { name: s.name || 'Neznámé', count: s.count }; }));
    table('t-size', arr(d.size && d.size.stats).map(function (s) { return { name: sizeName(s.name), count: s.count }; }));
  }
  var SIZES = { 'phones': 'Mobily', 'large phones, small tablets': 'Velké mobily a malé tablety', 'tablets and small laptops': 'Tablety a malé notebooky', 'computer monitors': 'Počítačové monitory', 'computer monitors larger than hd': 'Monitory větší než HD', 'unknown': 'Neznámé' };
  function sizeName(n) { var k = String(n || '').toLowerCase(); return SIZES[k] || n || 'Neznámé'; }
  function fmtDay(s) { var m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(s); return m ? (+m[3]) + '. ' + (+m[2]) + '. ' + m[1] : s; }

  function table(id, rows) {
    var box = $(id); clear(box);
    rows = rows.filter(function (r) { return (Number(r.count) || 0) > 0; });
    if (!rows.length) { box.appendChild(el('div', 'empty', 'Zatím žádná data.')); return; }
    var max = 0; rows.forEach(function (r) { if (r.count > max) max = r.count; });
    rows.forEach(function (r) {
      var row = el('div', 'r'), f = el('div', 'fill');
      f.style.width = Math.max(2, Math.round(100 * r.count / max)) + '%';
      var n = el('span', 'n', String(r.name)); n.title = String(r.name);
      row.appendChild(f); row.appendChild(n); row.appendChild(el('span', 'c', nf(r.count)));
      box.appendChild(row);
    });
  }

  var NS = 'http://www.w3.org/2000/svg';
  function sv(tag, attrs, text) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    return e;
  }
  function chart(days) {
    var box = $('chart'); clear(box);
    if (period === 0) { var i = 0; while (i < days.length - 1 && !days[i].n) i++; days = days.slice(i); }
    if (!days.length || !days.some(function (s) { return s.n > 0; })) {
      var t = el('div', 'tbl'); t.appendChild(el('div', 'empty', 'Zatím žádná data.')); box.appendChild(t); return;
    }
    var W = 720, Ht = 240, L = 40, R = 8, T = 10, B = 28, pw = W - L - R, ph = Ht - T - B;
    var max = 0; days.forEach(function (s) { if (s.n > max) max = s.n; });
    var step = 1;
    if (max > 5) { step = Math.pow(10, Math.floor(Math.log(max) / Math.LN10)); var m0 = max / step; step = step * (m0 <= 2 ? 0.5 : m0 <= 5 ? 1 : 2); }
    var top = Math.ceil(max / step) * step;
    var svg = sv('svg', { viewBox: '0 0 ' + W + ' ' + Ht, role: 'img', 'aria-label': 'Graf návštěv po dnech' });
    for (var v = 0; v <= top + 1e-9; v += step) {
      var y = T + ph - ph * v / top;
      svg.appendChild(sv('line', { x1: L, x2: W - R, y1: y, y2: y, 'class': 'gl' }));
      svg.appendChild(sv('text', { x: L - 6, y: y + 4, 'text-anchor': 'end', 'class': 'ax' }, nf(v)));
    }
    var n = days.length, slot = pw / n, bw = Math.max(1, slot * 0.76);
    var every = Math.max(1, Math.ceil(n / 8));
    days.forEach(function (s, i) {
      var h = ph * s.n / top, x = L + i * slot + (slot - bw) / 2;
      var r = sv('rect', { x: x.toFixed(2), y: (T + ph - h).toFixed(2), width: bw.toFixed(2), height: Math.max(h, s.n ? 1 : 0).toFixed(2), 'class': 'bar1' });
      r.appendChild(sv('title', {}, fmtDay(s.day) + ': ' + nf(s.n)));
      svg.appendChild(r);
      if (i % every === 0) {
        var m = /^\d{4}-(\d\d)-(\d\d)$/.exec(s.day);
        svg.appendChild(sv('text', { x: (x + bw / 2).toFixed(1), y: Ht - 8, 'text-anchor': 'middle', 'class': 'ax' }, m ? (+m[2]) + '. ' + (+m[1]) + '.' : s.day));
      }
    });
    box.appendChild(svg);
  }

  // ---- ovládání ----
  function markPeriod() {
    var bs = $('periods').querySelectorAll('button');
    for (var i = 0; i < bs.length; i++) bs[i].classList.toggle('on', Number(bs[i].getAttribute('data-p')) === period);
  }
  $('periods').addEventListener('click', function (ev) {
    var b = ev.target.closest ? ev.target.closest('button[data-p]') : null;
    if (!b) return;
    period = Number(b.getAttribute('data-p')); load();
  });
  $('forget').addEventListener('click', function () {
    token++; setKey(''); memTok = ''; $('passin').value = ''; $('keyin').value = ''; showKeyForm('');
  });
  $('keyform').addEventListener('submit', function (ev) {
    ev.preventDefault();
    var k = $('keyin').value.trim();
    if (k.length < 10 || k.length > 200 || !/^[\x21-\x7e]+$/.test(k)) { showKeyForm('Klíč vypadá neplatně. Zkopíruj ho celý z GoatCounteru (Settings → API).'); return; }
    setKey(k); $('keyin').value = ''; load();
  });
  $('passform').addEventListener('submit', function (ev) {
    ev.preventDefault();
    var pw = $('passin').value;
    if (!pw) { passMsg('Zadej heslo.'); return; }
    if (!PPK.ok()) { passMsg('Tento prohlížeč nebo adresa nepodporuje šifrování (vyžaduje https). Použij „Mám API klíč“.'); return; }
    passMsg('Odemykám…');
    fetch('key.json', { cache: 'no-store', credentials: 'omit' }).catch(function () { throw new Fail('net'); }).then(function (r) {
      if (r.status === 404) throw new Fail('nokey');
      if (!r.ok) throw new Fail('http', r.status);
      return r.json().catch(function () { throw new Fail('bad'); });
    }).then(function (obj) {
      return PPK.decrypt(obj, pw).catch(function (e) { throw new Fail(e && e.message === 'format' ? 'bad' : 'pw'); });
    }).then(function (t) {
      if (!t) throw new Fail('bad');
      memTok = t; if ($('remember').checked) setKey(t);
      $('passin').value = ''; passMsg(''); load();
    }).catch(function (e) {
      var k = e && e.kind;
      if (k === 'nokey') { passMsg(''); $('nokey').hidden = false; }
      else if (k === 'pw') passMsg('Nesprávné heslo.');
      else if (k === 'net') passMsg('Nepodařilo se načíst key.json. Zkontroluj připojení.');
      else passMsg('Soubor key.json je poškozený. Vytvoř ho znovu v nastavení hesla.');
    });
  });
  load();
}());
