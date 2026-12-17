// Referenční dekodér dlaždic terénu beta2 (formát PDT1, viz beta2/data/terrain/README.md).
// Bez závislostí. Funguje v prohlížeči (DecompressionStream) i v Node 18+ (stejné API).
// Použití: const t = await decodeTile(await (await fetch(url)).arrayBuffer());
//   t.heights  Float32Array (nz*nx), výška v m n. m., řádek = z, sloupec = x
//   t.q        Uint16Array (nz*nx) surové kvantizované hodnoty (NODATA = 65535)
//   t.nx, t.nz, t.lod, t.tx, t.tz, t.step, t.x0, t.z0, t.offset, t.quant
(function (root) {
  'use strict';
  var HEADER = 40;

  async function gunzip(buf) {
    var u8 = new Uint8Array(buf);
    // Některé servery posílají .dem s Content-Encoding: gzip (prohlížeč pak už rozbalil) – podle magic poznáme obojí.
    if (u8.length < 2 || u8[0] !== 0x1f || u8[1] !== 0x8b) return u8;
    var ds = new DecompressionStream('gzip');
    var stream = new Blob([u8]).stream().pipeThrough(ds);
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }

  function parse(raw) {
    var dv = new DataView(raw.buffer, raw.byteOffset, raw.byteLength);
    if (raw[0] !== 0x50 || raw[1] !== 0x44 || raw[2] !== 0x54 || raw[3] !== 0x31) throw new Error('špatný magic dlaždice');
    if (raw[4] !== 1) throw new Error('nepodporovaná verze ' + raw[4]);
    var t = {
      lod: raw[5], flags: raw[6],
      nx: dv.getUint16(8, true), nz: dv.getUint16(10, true),
      tx: dv.getInt32(12, true), tz: dv.getInt32(16, true),
      step: dv.getFloat32(20, true), offset: dv.getFloat32(24, true), quant: dv.getFloat32(28, true),
      x0: dv.getFloat32(32, true), z0: dv.getFloat32(36, true)
    };
    var n = t.nx * t.nz;
    var z = new Uint16Array(n);
    if (t.flags & 1) {
      for (var i = 0; i < n; i++) z[i] = raw[HEADER + i] | (raw[HEADER + n + i] << 8);
    } else {
      for (var j = 0; j < n; j++) z[j] = raw[HEADER + 2 * j] | (raw[HEADER + 2 * j + 1] << 8);
    }
    // zigzag + kumulativní součet po řádcích (modulo 65536); první sloupec se sčítá shora dolů
    var q = new Uint16Array(n);
    var nx = t.nx, nz = t.nz, first = 0;
    for (var r = 0; r < nz; r++) {
      var o = r * nx;
      var d = z[o];
      first = (first + ((d >>> 1) ^ -(d & 1))) & 0xffff;
      var v = first;
      q[o] = v;
      for (var c = 1; c < nx; c++) {
        d = z[o + c];
        v = (v + ((d >>> 1) ^ -(d & 1))) & 0xffff;
        q[o + c] = v;
      }
    }
    var h = new Float32Array(n);
    for (var k = 0; k < n; k++) h[k] = q[k] === 65535 ? NaN : Math.fround(t.offset + q[k] * t.quant);
    t.q = q; t.heights = h;
    return t;
  }

  async function decodeTile(buf) { return parse(await gunzip(buf)); }

  var api = { decodeTile: decodeTile, parseRaw: parse, gunzip: gunzip };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.PPTerrainDecode = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
