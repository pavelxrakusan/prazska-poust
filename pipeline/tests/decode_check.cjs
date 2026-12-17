// Pomocník pro test_js_decoder.py: dekóduje zadané soubory .dem referenčním dekodérem a vypíše JSON
// {soubor: {q: sha256 surových hodnot, h: sha256 výšek (float32 LE), nx, nz, tx, tz, lod}}.
// Spuštění: node decode_check.js soubor1.dem soubor2.dem ...
'use strict';
const fs = require('fs');
const crypto = require('crypto');
const path = require('path');
const vm = require('vm');
// terrain_decode.js je klasický skript (UMD); package.json projektu má type=module, proto ho spustíme přes vm
vm.runInThisContext(fs.readFileSync(path.join(__dirname, '..', 'js', 'terrain_decode.js'), 'utf8'), { filename: 'terrain_decode.js' });
const dec = globalThis.PPTerrainDecode;

(async () => {
  const out = {};
  for (const f of process.argv.slice(2)) {
    const buf = fs.readFileSync(f);
    const t = await dec.decodeTile(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength));
    const sha = (ta) => crypto.createHash('sha256').update(Buffer.from(ta.buffer, ta.byteOffset, ta.byteLength)).digest('hex');
    // NaN (NODATA) by měly stejné bity, jen když je Python zapíše stejně; v datech NODATA není, ale test to hlídá přes q
    out[f] = { q: sha(t.q), h: sha(t.heights), nx: t.nx, nz: t.nz, tx: t.tx, tz: t.tz, lod: t.lod };
  }
  process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
