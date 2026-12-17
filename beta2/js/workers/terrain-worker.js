'use strict';
// Beta2 – worker terénu: stažení a dekódování dlaždic DMR 5G (formát PDT1) mimo hlavní vlákno.
// Dekodér je referenční pipeline/js/terrain_decode.js (jediný zdroj pravdy, test pipeline/tests/test_js_decoder.py ho ověřuje bit po bitu proti Pythonu).
// Zprávy (hlavní vlákno -> worker):
//   {id, op:'tile', url, n, step}           stáhne a dekóduje dlaždici
//   {id, op:'synth', kids:[q0..q3|null], n, step}  složí dlaždici dvojnásobné velikosti z 4 potomků (každý 2. vzorek, chybějící = NODATA)
// Odpověď: {id, ok, q:Uint16Array, nrm:Uint8Array (RG8: normála x,z), err:[chyba pro krok 1,2,4,…], kidErr2, minH, maxH, ms, bytes} nebo {id, ok:false, why}
importScripts('../../../pipeline/js/terrain_decode.js');
var ND = 65535, OFF = 150, QU = 0.05;

function hq(v) { return OFF + v * QU; }

// normály z výškového pole (centrální diference, na okraji jednostranné), uložené jako RG8 (x, z; y se dopočítá v shaderu)
function normals(q, n, step) {
  var out = new Uint8Array(n * n * 2), r, c;
  for (r = 0; r < n; r++) for (c = 0; c < n; c++) {
    var i = r * n + c, v = q[i];
    if (v === ND) { out[i * 2] = 128; out[i * 2 + 1] = 128; continue; }
    var h = hq(v);
    var cl = c > 0 && q[i - 1] !== ND ? hq(q[i - 1]) : h, cr = c < n - 1 && q[i + 1] !== ND ? hq(q[i + 1]) : h;
    var ru = r > 0 && q[i - n] !== ND ? hq(q[i - n]) : h, rd = r < n - 1 && q[i + n] !== ND ? hq(q[i + n]) : h;
    var dx = (cr - cl) / (((c > 0 && c < n - 1) ? 2 : 1) * step), dz = (rd - ru) / (((r > 0 && r < n - 1) ? 2 : 1) * step);
    var nx = -dx, ny = 1, nz = -dz, l = Math.sqrt(nx * nx + ny * ny + nz * nz);
    out[i * 2] = Math.max(0, Math.min(255, Math.round((nx / l) * 127.5 + 127.5)));
    out[i * 2 + 1] = Math.max(0, Math.min(255, Math.round((nz / l) * 127.5 + 127.5)));
  }
  return out;
}

// největší svislá odchylka sítě s krokem s (každý s-tý vzorek, dělení čtverce úhlopříčkou (i,j)-(i+1,j+1) jako v shaderu) od plných dat
function strideErr(q, n, s) {
  var cells = n - 1, e = 0, r, c;
  for (r = 0; r < n; r++) {
    var r0 = Math.min(cells - s, Math.floor(r / s) * s), fr = (r - r0) / s;
    for (c = 0; c < n; c++) {
      var v = q[r * n + c]; if (v === ND) continue;
      var c0 = Math.min(cells - s, Math.floor(c / s) * s), fc = (c - c0) / s;
      var a = q[r0 * n + c0], b = q[r0 * n + c0 + s], cc = q[(r0 + s) * n + c0], d = q[(r0 + s) * n + c0 + s];
      if (a === ND || b === ND || cc === ND || d === ND) continue;
      // trojúhelník (a, cc, d) pro fr >= fc, jinak (a, d, b)
      var hi = fr >= fc ? hq(a) + (hq(d) - hq(cc)) * fc + (hq(cc) - hq(a)) * fr : hq(a) + (hq(b) - hq(a)) * fc + (hq(d) - hq(b)) * fr;
      var dd = Math.abs(hq(v) - hi); if (dd > e) e = dd;
    }
  }
  return e;
}

function analyse(q, n, step) {
  var mn = 1e9, mx = -1e9, i, cells = n - 1;
  for (i = 0; i < q.length; i++) { var v = q[i]; if (v === ND) continue; if (v < mn) mn = v; if (v > mx) mx = v; }
  var err = [0];   // err[k] = chyba pro krok 2^k
  for (var s = 2; s <= cells && cells % s === 0 && cells / s >= 8; s *= 2) err.push(Math.round(strideErr(q, n, s) * 100) / 100);
  return { minH: mn <= mx ? hq(mn) : 0, maxH: mn <= mx ? hq(mx) : 0, err: err, nrm: normals(q, n, step) };
}

function synth(kids, n) {
  var q = new Uint16Array(n * n), h = (n - 1) / 2, r, c;
  q.fill(ND);
  for (r = 0; r < n; r++) {
    var ky = r >= h ? 1 : 0, rr = 2 * r - (n - 1) * ky;
    for (c = 0; c < n; c++) {
      var kx = c >= h ? 1 : 0, k = kids[ky * 2 + kx];
      if (!k) continue;
      q[r * n + c] = k[rr * n + 2 * c - (n - 1) * kx];
    }
  }
  return q;
}

onmessage = function (e) {
  var m = e.data, t0 = performance.now();
  if (m.op === 'tile') {
    fetch(m.url).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer(); })
      .then(function (buf) {
        var bytes = buf.byteLength;
        return PPTerrainDecode.decodeTile(buf).then(function (t) {
          if (t.nx !== m.n || t.nz !== m.n) throw new Error('rozměr ' + t.nx + 'x' + t.nz);
          if (Math.abs(t.offset - OFF) > 1e-3 || Math.abs(t.quant - QU) > 1e-6) throw new Error('kvantizace');
          var a = analyse(t.q, m.n, m.step);
          postMessage({ id: m.id, ok: true, q: t.q, nrm: a.nrm, err: a.err, minH: a.minH, maxH: a.maxH, ms: performance.now() - t0, bytes: bytes }, [t.q.buffer, a.nrm.buffer]);
        });
      }).catch(function (err) { postMessage({ id: m.id, ok: false, why: String(err && err.message || err) }); });
  } else if (m.op === 'synth') {
    try {
      var q = synth(m.kids, m.n), a = analyse(q, m.n, m.step);
      postMessage({ id: m.id, ok: true, q: q, nrm: a.nrm, err: a.err, minH: a.minH, maxH: a.maxH, ms: performance.now() - t0, bytes: 0 }, [q.buffer, a.nrm.buffer]);
    } catch (err) { postMessage({ id: m.id, ok: false, why: String(err && err.message || err) }); }
  }
};
