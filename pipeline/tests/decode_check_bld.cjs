// Pomocník pro test_buildings.py: dekóduje dlaždice budov JS dekodérem a vypíše sha256 polí záznamu, vrcholů a čísel domovních.
'use strict';
const fs = require('fs');
const crypto = require('crypto');
const path = require('path');
const vm = require('vm');
vm.runInThisContext(fs.readFileSync(path.join(__dirname, '..', 'js', 'buildings_decode.js'), 'utf8'), { filename: 'buildings_decode.js' });
const dec = globalThis.PPBuildingsDecode;
const sha = (ta) => crypto.createHash('sha256').update(Buffer.from(ta.buffer, ta.byteOffset, ta.byteLength)).digest('hex');

(async () => {
  const out = { _fields: dec.FIELDS };
  for (const f of process.argv.slice(2)) {
    const buf = fs.readFileSync(f);
    const t = await dec.decodeTile(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength));
    const rec = {};
    for (const k of Object.keys(t.rec)) rec[k] = sha(t.rec[k]);
    const tel = [];
    for (let i = 0; i < t.n; i++) tel.push(t.tel(i));
    out[f] = { n: t.n, tx: t.tx, tz: t.tz, rec, verts: sha(t.verts), ringLen: sha(t.ringLen),
               tel: crypto.createHash('sha256').update(tel.join('\n')).digest('hex') };
  }
  process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
