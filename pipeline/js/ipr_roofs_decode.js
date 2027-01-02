// Referenční dekodér dlaždic střech IPR (formát PIR1, viz data/buildings/ipr/README.md).
// Bez závislostí. Funguje v prohlížeči i ve workeru (DecompressionStream) a v Node 18+.
// Použití: const t = await PPIprRoofsDecode.decodeTile(await (await fetch(url)).arrayBuffer());
//   t.tx, t.tz, t.n, t.ox (= tx*1280), t.oz
//   t.kod        Uint32Array(n)      kód stavebního objektu RÚIAN (kod, stejný jako v PBD1)
//   t.eave       Float32Array(n)     okap (10. percentil profilu), m n. m.
//   t.vOff       Uint32Array(n+1)    začátky vrcholů budovy i v t.pos (po vrcholech)
//   t.pos        Float32Array(3*nv)  vrchol = (x lokálně k dlaždici, y m n. m., z lokálně k dlaždici); světově x + ox, z + oz
//   t.tOff       Uint32Array(n+1)    začátky trojúhelníků budovy i v t.cls (po trojúhelnících)
//   t.idx        Uint16Array(3*nt)   indexy (lokální k budově i: přičti t.vOff[i]), vinutí tak, že střechy hledí nahoru
//   t.cls        Uint8Array(nt)      třída: 0 šikmá střecha, 1 plochá střecha, 2 bok detailu, 3 vršek detailu
//   t.eOff       Uint32Array(n+1)    začátky hran profilu budovy i v t.pc (po hranách)
//   t.pc         Uint8Array(ne)      počet bodů profilu hrany; hrany jdou v pořadí prstenců a hran půdorysu RÚIAN (PBD1), hrana s
//                                    délkou < 5 cm má 0 bodů
//   t.pOff       Uint32Array(ne+1)   začátky bodů hrany v t.pt / t.ph
//   t.pt         Float32Array(np)    poloha bodu na hraně 0..1 (od prvního vrcholu hrany ke druhému)
//   t.ph         Float32Array(np)    výška vršku stěny v bodě, m n. m.
//   t.find(kod)  index budovy v dlaždici nebo -1
// Formát musí odpovídat pipeline/build/ipr_roofs.py (encode_tile/decode_tile, hlídá pipeline/tests/test_ipr_roofs.py).
(function (root) {
  'use strict';
  var TILE = 1280;
  var Q = 0.05;        // m, kvantum vrcholů a výšek
  var Y_OFF = 150;     // m, výšky u16 = (y - 150) / 0,05

  async function gunzip(buf) {
    var u8 = new Uint8Array(buf);
    if (u8.length < 2 || u8[0] !== 0x1f || u8[1] !== 0x8b) return u8;
    var stream = new Blob([u8]).stream().pipeThrough(new DecompressionStream('gzip'));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }

  function parse(raw) {
    if (raw.length < 16 || raw[0] !== 0x50 || raw[1] !== 0x49 || raw[2] !== 0x52 || raw[3] !== 0x31) throw new Error('špatný magic dlaždice střech IPR');
    var dv = new DataView(raw.buffer, raw.byteOffset, raw.byteLength);
    var tx = dv.getInt32(4, true), tz = dv.getInt32(8, true), n = dv.getUint32(12, true);
    // první průchod: součty (budova = kod u32, okap u16, nv u32, nt u32, npb u32 = 18 B, pak vrcholy 6 B, indexy 6 B na trojúhelník, třídy, profil)
    var o = 16, nvT = 0, ntT = 0, neT = 0, npT = 0, i;
    for (i = 0; i < n; i++) {
      var nv0 = dv.getUint32(o + 6, true), nt0 = dv.getUint32(o + 10, true), npb0 = dv.getUint32(o + 14, true);
      nvT += nv0; ntT += nt0;
      var q = o + 18 + 6 * nv0 + 6 * nt0 + nt0, end = q + npb0;
      while (q < end) { var c = raw[q]; neT++; npT += c; q += 1 + 4 * c; }
      if (q !== end) throw new Error('poškozený profil budovy ' + i);
      o = end;
    }
    if (o !== raw.length) throw new Error('nesedí délka dlaždice střech IPR');
    var t = {
      tx: tx, tz: tz, n: n, ox: tx * TILE, oz: tz * TILE,
      kod: new Uint32Array(n), eave: new Float32Array(n),
      vOff: new Uint32Array(n + 1), pos: new Float32Array(3 * nvT),
      bad: new Uint8Array(n), tOff: new Uint32Array(n + 1), idx: new Uint16Array(3 * ntT), cls: new Uint8Array(ntT),
      eOff: new Uint32Array(n + 1), pc: new Uint8Array(neT), pOff: new Uint32Array(neT + 1),
      pt: new Float32Array(npT), ph: new Float32Array(npT), _map: null
    };
    o = 16;
    var vi = 0, ti = 0, ei = 0, pi = 0;
    for (i = 0; i < n; i++) {
      t.kod[i] = dv.getUint32(o, true);
      t.eave[i] = Y_OFF + dv.getUint16(o + 4, true) * Q;
      var nv = dv.getUint32(o + 6, true), nt = dv.getUint32(o + 10, true), npb = dv.getUint32(o + 14, true);
      o += 18;
      t.vOff[i] = vi; t.tOff[i] = ti; t.eOff[i] = ei;
      for (var k = 0; k < nv; k++) {
        t.pos[3 * (vi + k)] = dv.getInt16(o + 6 * k, true) * Q;
        t.pos[3 * (vi + k) + 1] = Y_OFF + dv.getUint16(o + 6 * k + 4, true) * Q;
        t.pos[3 * (vi + k) + 2] = dv.getInt16(o + 6 * k + 2, true) * Q;
      }
      o += 6 * nv;
      for (k = 0; k < 3 * nt; k++) { var ix = dv.getUint16(o + 2 * k, true); t.idx[3 * ti + k] = ix; if (ix >= nv) t.bad[i] = 1; }   // index mimo budovu = budovu vynechat
      o += 6 * nt;
      for (k = 0; k < nt; k++) t.cls[ti + k] = raw[o + k];
      o += nt;
      var end2 = o + npb;
      while (o < end2) {
        var cnt = raw[o++];
        t.pc[ei] = cnt; t.pOff[ei] = pi; ei++;
        for (k = 0; k < cnt; k++) {
          t.pt[pi] = dv.getUint16(o, true) / 65535;
          t.ph[pi] = Y_OFF + dv.getUint16(o + 2, true) * Q;
          pi++; o += 4;
        }
      }
      vi += nv; ti += nt;
    }
    t.vOff[n] = vi; t.tOff[n] = ti; t.eOff[n] = ei; t.pOff[neT] = pi;
    t.find = function (kod) {
      if (!t._map) { t._map = new Map(); for (var j = 0; j < n; j++) t._map.set(t.kod[j], j); }
      var r = t._map.get(kod);
      return r === undefined || t.bad[r] ? -1 : r;
    };
    return t;
  }

  async function decodeTile(buf) { return parse(await gunzip(buf)); }

  var api = { decodeTile: decodeTile, parseRaw: parse, gunzip: gunzip, TILE: TILE, Q: Q, Y_OFF: Y_OFF };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.PPIprRoofsDecode = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
