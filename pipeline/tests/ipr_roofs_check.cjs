// Pomocník pro test_ipr_roofs.py: dekóduje dlaždice PIR1 JS dekodérem a vypíše sha256 všech polí (bajty typed arrays).
'use strict';
const fs = require('fs');
const crypto = require('crypto');
const path = require('path');
const vm = require('vm');
vm.runInThisContext(fs.readFileSync(path.join(__dirname, '..', 'js', 'ipr_roofs_decode.js'), 'utf8'), { filename: 'ipr_roofs_decode.js' });
const dec = globalThis.PPIprRoofsDecode;
const sha = (ta) => crypto.createHash('sha256').update(Buffer.from(ta.buffer, ta.byteOffset, ta.byteLength)).digest('hex');
const FIELDS = ['kod', 'eave', 'vOff', 'pos', 'tOff', 'idx', 'cls', 'eOff', 'pc', 'pOff', 'pt', 'ph'];

(async () => {
  const out = {};
  for (const f of process.argv.slice(2)) {
    const buf = fs.readFileSync(f);
    const t = await dec.decodeTile(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength));
    const o = { n: t.n, tx: t.tx, tz: t.tz, ox: t.ox, oz: t.oz, find0: t.n ? t.find(t.kod[0]) : -1, findX: t.find(0xffffffff) };
    for (const k of FIELDS) o[k] = sha(t[k]);
    out[f] = o;
  }
  process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
