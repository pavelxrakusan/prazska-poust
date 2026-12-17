// Referenční dekodér dlaždic budov beta2 (formát PBD1, viz beta2/data/buildings/README.md).
// Bez závislostí. Funguje v prohlížeči (DecompressionStream) i v Node 18+.
// Použití: const t = await PPBuildingsDecode.decodeTile(await (await fetch(url)).arrayBuffer());
//   t.n, t.tx, t.tz, t.quant
//   t.rec.<pole>   typované pole (délka n) pro každé pole záznamu (kod, eave, ridge, roof, ...), surové hodnoty
//   t.ringLen      Uint16Array délek prstenců, t.ringEnd Uint32Array (nr+1) kumulativní začátky
//   t.verts        Float64Array (2 * počet vrcholů): světové x, z (m), vrchol i = (verts[2i], verts[2i+1])
//   t.ringsOf(i)   [{start, count, hole}] prstence budovy i (start = index vrcholu; hole = záporná plocha)
//   t.tel(i)       číslo domovní (řetězec)
//   t.heights(i)   {foot m n. m., eave m, ridge m} (nad patou eave/ridge)
(function (root) {
  'use strict';
  var HEADER = 36;
  var TILE = 1280;
  // [jméno, typ, offset] – musí odpovídat pipeline/build/bld_io.py (hlídá test_buildings_js_decoder)
  var FIELDS = [
    ['kod', 'u4', 0], ['iskn', 'u4', 4], ['ring_start', 'u4', 8], ['str_off', 'u4', 12], ['zastavena', 'u4', 16],
    ['podlahova', 'u4', 20], ['obestaveny', 'u4', 24], ['cast_obce', 'u4', 28], ['foot', 'u2', 32], ['eave', 'u2', 34],
    ['ridge', 'u2', 36], ['cx', 'i2', 38], ['cz', 'i2', 40], ['rect_a', 'u2', 42], ['rect_b', 'u2', 44],
    ['ridge_len', 'u2', 46], ['ridge_off', 'i2', 48], ['byty', 'u2', 50], ['rok', 'u2', 52], ['area', 'u2', 54],
    ['str_len', 'u1', 56], ['podlazi', 'u1', 57], ['vyuziti', 'u1', 58], ['konstrukce', 'u1', 59], ['vytah', 'u1', 60],
    ['vytapeni', 'u1', 61], ['typ_so', 'u1', 62], ['roof', 'u1', 63], ['azim', 'u1', 64], ['slope', 'u1', 65],
    ['hsrc', 'u1', 66], ['fit_rms', 'u1', 67], ['terr_range', 'u1', 68], ['flags', 'u1', 69], ['ring_count', 'u1', 70],
    ['reserved', 'u1', 71]
  ];
  var REC = 72;

  async function gunzip(buf) {
    var u8 = new Uint8Array(buf);
    if (u8.length < 2 || u8[0] !== 0x1f || u8[1] !== 0x8b) return u8;
    var ds = new DecompressionStream('gzip');
    var stream = new Blob([u8]).stream().pipeThrough(ds);
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }

  function parse(raw) {
    var dv = new DataView(raw.buffer, raw.byteOffset, raw.byteLength);
    if (raw[0] !== 0x50 || raw[1] !== 0x42 || raw[2] !== 0x44 || raw[3] !== 0x31) throw new Error('špatný magic dlaždice budov');
    if (raw[4] !== 1) throw new Error('nepodporovaná verze ' + raw[4]);
    var recSize = dv.getUint16(6, true);
    if (recSize !== REC) throw new Error('nečekaná velikost záznamu ' + recSize);
    var tx = dv.getInt32(8, true), tz = dv.getInt32(12, true);
    var n = dv.getUint32(16, true), nr = dv.getUint32(20, true), nv = dv.getUint32(24, true), ns = dv.getUint32(28, true);
    var quant = dv.getFloat32(32, true);
    var o = HEADER;
    var rec = {};
    for (var f = 0; f < FIELDS.length; f++) {
      var name = FIELDS[f][0], ty = FIELDS[f][1], off = FIELDS[f][2];
      var arr = ty === 'u4' ? new Uint32Array(n) : ty === 'u2' ? new Uint16Array(n) : ty === 'i2' ? new Int16Array(n) : new Uint8Array(n);
      for (var i = 0; i < n; i++) {
        var p = o + i * REC + off;
        arr[i] = ty === 'u4' ? dv.getUint32(p, true) : ty === 'u2' ? dv.getUint16(p, true) : ty === 'i2' ? dv.getInt16(p, true) : raw[p];
      }
      rec[name] = arr;
    }
    o += n * REC;
    var ringLen = new Uint16Array(nr), ringEnd = new Uint32Array(nr + 1);
    for (var r = 0; r < nr; r++) { ringLen[r] = dv.getUint16(o + 2 * r, true); ringEnd[r + 1] = ringEnd[r] + ringLen[r]; }
    o += nr * 2;
    var ox = tx * TILE, oz = tz * TILE;
    var verts = new Float64Array(nv * 2);
    for (var v = 0; v < nv; v++) {
      verts[2 * v] = dv.getInt16(o + 4 * v, true) * quant + ox;
      verts[2 * v + 1] = dv.getInt16(o + 4 * v + 2, true) * quant + oz;
    }
    o += nv * 4;
    var strings = raw.subarray(o, o + ns);
    var td = new TextDecoder('utf-8');
    return {
      n: n, tx: tx, tz: tz, quant: quant, rec: rec, ringLen: ringLen, ringEnd: ringEnd, verts: verts,
      ringsOf: function (i) {
        var out = [], s = rec.ring_start[i];
        for (var k = 0; k < rec.ring_count[i]; k++) {
          var a = ringEnd[s + k], b = ringEnd[s + k + 1], area = 0;
          for (var j = a; j < b; j++) {
            var j2 = j + 1 < b ? j + 1 : a;
            area += verts[2 * j] * verts[2 * j2 + 1] - verts[2 * j2] * verts[2 * j + 1];
          }
          out.push({ start: a, count: b - a, hole: area < 0 });
        }
        return out;
      },
      tel: function (i) { return td.decode(strings.subarray(rec.str_off[i], rec.str_off[i] + rec.str_len[i])); },
      heights: function (i) { return { foot: 150 + rec.foot[i] * 0.1, eave: rec.eave[i] * 0.1, ridge: rec.ridge[i] * 0.1 }; }
    };
  }

  async function decodeTile(arrayBuffer) { return parse(await gunzip(arrayBuffer)); }

  var api = { decodeTile: decodeTile, FIELDS: FIELDS, RECORD_SIZE: REC };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.PPBuildingsDecode = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
