// Pomocník pro test_osm_js.py: dekóduje .pvt soubory pipeline/js/vector_decode.js a vypíše sha256 jednotlivých polí.
'use strict';
const fs = require('fs');
const crypto = require('crypto');
const path = require('path');
const vm = require('vm');
vm.runInThisContext(fs.readFileSync(path.join(__dirname, '..', 'js', 'vector_decode.js'), 'utf8'), { filename: 'vector_decode.js' });
const dec = globalThis.PPVectorDecode;
const sha = (ta) => crypto.createHash('sha256').update(Buffer.from(ta.buffer, ta.byteOffset, ta.byteLength)).digest('hex');

(async () => {
  const out = {};
  for (const f of process.argv.slice(2)) {
    const buf = fs.readFileSync(f);
    const t = await dec.decodeTile(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength));
    const o = { dataset: t.dataset, tx: t.tx, tz: t.tz, layers: {} };
    for (const [n, L] of Object.entries(t.layers)) {
      const cols = {};
      for (const [cn, a] of Object.entries(L.cols)) cols[cn] = sha(a);
      o.layers[n] = { kind: L.kind, quant: L.quant, nfeat: L.nfeat, rc: sha(L.ringCounts), rv: sha(L.ringVerts),
        qx: sha(L.qx), qz: sha(L.qz), x: sha(L.x), z: sha(L.z), cols, colTypes: L.colTypes, strings: L.strings };
    }
    out[f] = o;
  }
  process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
