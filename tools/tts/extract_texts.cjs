// Vytáhne pevné hlášky hry (HLINES z js/94-velitel.js, rádio misí z mise-*.js) do JSONu na stdout.
// Spuštění z kořene projektu: node tools/tts/extract_texts.cjs > .cache/tts/texts.json
const fs = require('fs');
global.window = {};
for (const f of fs.readdirSync('.').filter(x => /^mise-.*\.js$/.test(x)).sort()) {
  (0, eval)(fs.readFileSync(f, 'utf8'));
}
const radio = [];
for (const b of window.PP_MIS || []) {
  for (const m of b.mis) {
    for (const t of Object.values(m.radio || {})) {
      if (typeof t === 'string' && radio.indexOf(t) < 0) radio.push(t);
    }
  }
}
// HLINES: výřez z js/94-velitel.js (literál mezi "var HLINES=" a "};" na vlastním řádku)
const src = fs.readFileSync('js/94-velitel.js', 'utf8');
const i0 = src.indexOf('var HLINES=');
const i1 = src.indexOf('\n};', i0);
const HL = (0, eval)('(' + src.slice(i0 + 11, i1 + 2) + ')');
const hero = {};
for (const fac of Object.keys(HL)) {
  const set = [];
  for (const kind of Object.keys(HL[fac])) {
    const L = HL[fac][kind];
    const flat = Array.isArray(L[0]) ? [].concat(...L) : L;
    for (const t of flat) if (set.indexOf(t) < 0) set.push(t);
  }
  hero[fac] = set;
}
process.stdout.write(JSON.stringify({ radio, hero }, null, 1));
