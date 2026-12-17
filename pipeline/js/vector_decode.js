// Referenční dekodér vektorových dlaždic beta2 (formát PVT1, viz beta2/data/osm/README.md).
// Bez závislostí, prohlížeč (DecompressionStream) i Node 18+.
// Použití: const t = await PPVectorDecode.decodeTile(await (await fetch(url)).arrayBuffer());
//   t = { dataset, tx, tz, tile, x0, z0, layers: { jméno: { kind (1 bod, 2 linie, 3 polygon), quant, nfeat,
//         ringCounts (Uint16Array, počet kruhů/částí na prvek; u bodů prázdné), ringVerts (Uint16Array, vrcholů na kruh),
//         qx, qz (Int16Array, celá čísla v jednotkách quant, lokální k dlaždici), x, z (Float32Array, metry lokálně),
//         cols: { jméno: typed array }, colTypes: { jméno: 'u8'|'i8'|'u16'|'i16'|'u32'|'f32'|'str'|'f64' },
//         strings: [řetězce] (sloupec 'str' = index+1 do strings, 0 = žádný) } } }
// Světová poloha vrcholu: x0 + x, z0 + z (m). Polygon: první kruh prvku vnější, další díry, bez opakovaného posledního bodu.
(function (root) {
  'use strict';
  var HEADER = 32;
  var COLS = { 1: ['u8', Uint8Array, 1], 2: ['i8', Int8Array, 1], 3: ['u16', Uint16Array, 2], 4: ['i16', Int16Array, 2],
    5: ['u32', Uint32Array, 4], 6: ['f32', Float32Array, 4], 7: ['str', Uint16Array, 2], 8: ['f64', Float64Array, 8] };

  async function gunzip(buf) {
    var u8 = new Uint8Array(buf);
    if (u8.length < 2 || u8[0] !== 0x1f || u8[1] !== 0x8b) return u8;
    var stream = new Blob([u8]).stream().pipeThrough(new DecompressionStream('gzip'));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }

  // bajtové roviny (nejnižší bajty všech hodnot, pak vyšší) -> typed array
  function unshuffle(raw, off, n, Ctor, size) {
    var out = new Uint8Array(n * size);
    for (var b = 0; b < size; b++) {
      var base = off + b * n;
      for (var i = 0; i < n; i++) out[i * size + b] = raw[base + i];
    }
    return new Ctor(out.buffer);
  }

  function cumZigzag(z, n) {
    var q = new Int16Array(n), v = 0;
    for (var i = 0; i < n; i++) {
      var d = (z[i] >>> 1) ^ -(z[i] & 1);
      v += d;
      q[i] = v;
    }
    return q;
  }

  function parse(raw) {
    if (raw[0] !== 0x50 || raw[1] !== 0x56 || raw[2] !== 0x54 || raw[3] !== 0x31) throw new Error('špatný magic dlaždice');
    var dv = new DataView(raw.buffer, raw.byteOffset, raw.byteLength);
    if (raw[4] !== 1) throw new Error('nepodporovaná verze ' + raw[4]);
    var names = { 1: 'osm', 2: 'flood', 3: 'trees_ipr', 4: 'trees_osm' };
    var t = { dataset: names[raw[5]], tx: dv.getInt32(8, true), tz: dv.getInt32(12, true), tile: dv.getFloat32(16, true),
      x0: dv.getFloat32(20, true), z0: dv.getFloat32(24, true), layers: {} };
    var nl = dv.getUint16(6, true), off = HEADER, dec = new TextDecoder('utf-8');
    for (var l = 0; l < nl; l++) {
      var nlen = raw[off];
      var name = dec.decode(raw.subarray(off + 1, off + 1 + nlen));
      off += 1 + nlen;
      var L = { kind: raw[off], quant: dv.getFloat32(off + 4, true) };
      var ncols = raw[off + 1];
      L.nfeat = dv.getUint32(off + 8, true);
      var nrings = dv.getUint32(off + 12, true), nverts = dv.getUint32(off + 16, true);
      var nstr = dv.getUint32(off + 20, true), strbytes = dv.getUint32(off + 24, true);
      off += 28;
      var cols = [];
      for (var c = 0; c < ncols; c++) {
        var cl = raw[off + 1];
        cols.push([dec.decode(raw.subarray(off + 2, off + 2 + cl)), raw[off]]);
        off += 2 + cl;
      }
      L.ringCounts = new Uint16Array(L.kind !== 1 ? L.nfeat : 0);
      L.ringVerts = new Uint16Array(L.kind !== 1 ? nrings : 0);
      if (L.kind !== 1) {
        // kruhové tabulky jsou prosté u16 LE (bez bajtových rovin)
        for (var i = 0; i < L.nfeat; i++) L.ringCounts[i] = raw[off + 2 * i] | (raw[off + 2 * i + 1] << 8);
        off += 2 * L.nfeat;
        for (var j = 0; j < nrings; j++) L.ringVerts[j] = raw[off + 2 * j] | (raw[off + 2 * j + 1] << 8);
        off += 2 * nrings;
      }
      var zx = unshuffle(raw, off, nverts, Uint16Array, 2); off += 2 * nverts;
      var zz = unshuffle(raw, off, nverts, Uint16Array, 2); off += 2 * nverts;
      L.qx = cumZigzag(zx, nverts); L.qz = cumZigzag(zz, nverts);
      L.x = new Float32Array(nverts); L.z = new Float32Array(nverts);
      for (var k = 0; k < nverts; k++) { L.x[k] = Math.fround(L.qx[k] * L.quant); L.z[k] = Math.fround(L.qz[k] * L.quant); }
      L.cols = {}; L.colTypes = {};
      for (var m = 0; m < cols.length; m++) {
        var def = COLS[cols[m][1]];
        L.cols[cols[m][0]] = unshuffle(raw, off, L.nfeat, def[1], def[2]);
        L.colTypes[cols[m][0]] = def[0];
        off += L.nfeat * def[2];
      }
      L.strings = [];
      var p = off + 2 * nstr;
      for (var s = 0; s < nstr; s++) {
        var ln = raw[off + 2 * s] | (raw[off + 2 * s + 1] << 8);
        L.strings.push(dec.decode(raw.subarray(p, p + ln)));
        p += ln;
      }
      off += strbytes;
      t.layers[name] = L;
    }
    if (off !== raw.length) throw new Error('nesedí délka dlaždice');
    return t;
  }

  async function decodeTile(buf) { return parse(await gunzip(buf)); }

  var api = { decodeTile: decodeTile, parseRaw: parse, gunzip: gunzip };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.PPVectorDecode = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
