// Fáze 10, úkol 1: modely vozidel/letectva pro betu z tevy.dev (CC0) -> assets/models/units2/*.glb
//
//   docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev node tools/fetch_units2.mjs            # vše
//   docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev node tools/fetch_units2.mjs tank heli   # jen vybrané
//   ... --info (jen vypíše obsah zdrojů), --pin (vypíše sha256 stažených zdrojů)
//
// Idempotentní: zdroje se stahují jednou do .cache/units2/raw (ověřuje se sha256 pevně zapsané níže), výstup je deterministický,
// MANIFEST.json se přepisuje (datum stažení se zachová, pokud se sha256 zdroje nezměnilo).
// Závislosti (gltf-transform, meshoptimizer, three kvůli basis_transcoder.wasm) se instalují jen do .cache/units2/tool (npm, přesné verze), ne globálně.
//
// Převod: meshopt decode -> dequantize -> KTX2 -> RGBA (basis transcoder v node) -> barva vrcholu (vzorek textury * baseColorFactor)
//   -> zahodit textury/UV -> přepočet do jednoho tvaru: +z = předek, pivot = střed půdorysu na zemi, metry.
// Kontrakt s betou (ugPrep) – výstupní GLB má jen tyto uzly (vždy s world transformací zapečenou do vrcholů, pivot uzlu = translation):
//   body            vše statické
//   head            věž (+ hlaveň/radar/lafeta), otáčí se kolem svislé osy v pivotu (translation uzlu)
//   spin, spin2, spinM1, spinM2, spinM3   rotory (pivot = střed rotoru)
//   Každý uzel má mesh o 1–2 primitivech:
//     materiál `team`: hlavní plochy; COLOR_0 = ODSTÍN (šedá, násobí se barvou týmu; hodnoty ~0,5–1)
//     materiál `vc`:   ostatní díly (tmavý kov, guma, sklo, světla); COLOR_0 = skutečná barva
//   COLOR_0 je uint8 normalized RGBA a je v sRGB (jako texel textury). Dekódování: new THREE.Color().setRGB(r,g,b,THREE.SRGBColorSpace),
//   barva týmu = TC[team] (lineární) * dekódovaný odstín. Žádné textury, žádné UV, KHR_mesh_quantization (pozice int16, normála int8).
//   scene.extras = {unit, length_m, width_m, height_m, front:'+z', game_len_m, game_scale, pivots}.
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import path from 'node:path';
import fs from 'node:fs';

for (const ev of ['uncaughtException', 'unhandledRejection']) process.on(ev, (e) => { console.error('CHYBA:', String((e && e.stack) || e).slice(0, 900)); process.exit(1); });

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const TOOL = path.join(ROOT, '.cache/units2/tool');
const RAW = path.join(ROOT, '.cache/units2/raw');
const OUT = path.join(ROOT, 'assets/models/units2');
const TODAY = new Date().toISOString().slice(0, 10);
const BASE = 'https://tevy.dev/models/';

// ---------- konfigurace jednotek ----------
// src: id modelu na tevy.dev (v1/lod2.glb) a sha256 souboru. team: materiály hlavních ploch. head: uzly věže (první určuje pivot).
// spin: {skupina: [uzly]}. drop: uzly (i s potomky) k zahození. maxTri: zjednodušení. game_len: délka v betě (UNITGLB.len), z ní game_scale.
// plain: {materiál: [r,g,b] lineárně | číslo = násobek barvy}. darkNodes: uzly vždy tmavé (kola, hlaveň…).
const DARKN = /^(road_wheel|sprocket|idler|wheel_|steer_|skids|hoist_ram|boom_ram|underlift_ram|steering_wheel|hook|barrels?$|gun$|gun_mesh|propeller|gear_)/;
const SHAS = {   // sha256 zdrojových souborů v1/lod2.glb (ověřeno při stažení; změna = chyba)
  'main-battle-tank': 'a62a5f5f507bae7251177dc74bbad845a12b24e4acee1f98bf4e8786b7f87f44',
  'haul-truck': '5e86816c855a8954f218384f765cb4732dded555667ae98cbc4847a4c928aa90',
  'military-utility-vehicle': '5fafc9aba1f1e072fbbc3bde654dea5f743cd5e915e73ad23f3dd804983aaa73',
  'dune-buggy': 'f5aa9db2f3efc8121cda504816019acb2c2f29691a1812b23c58d166f41750d7',
  'semi-truck': '7886effedc2fda3c1477523c54a39d3e19ed9ab32f22ffeb4f82d918648046aa',
  'tracked-infantry-fighting-vehicle': '9ae9b63a42ae0e2fb8ecb86931a5b0d01c0df6fee2d965b880385586bfc467b5',
  'light-helicopter': '54fbab28e99c91bb080a0fcb56d16cc1392231ea8296ae863b7984c2f5b4c2f2',
  'quad-rotor-recon-drone': 'e45bbf31cb08864b038805d5075b7aa8bf36202cb8447be53c04219d6b5f9ec9',
  'tow-truck': '19094c62dbaedae14ee86a9918267b1f278303dc9c32eea7fb3799a8ffd27f99',
};
const UNITS = {
  tank: { src: 'main-battle-tank', team: ['main-battle-tank_body2'], head: ['turret'], tracks: true, game_len: 10, role: 'tank' },
  htank: { src: 'main-battle-tank', team: ['main-battle-tank_body2'], head: ['turret'], tracks: true, game_len: 12.2, role: 'těžký tank (základ tank + boční sukně, dvojitý pancíř věže, druhá hlaveň)', extra: 'htank' },
  harv: { src: 'haul-truck', team: ['haul-truck_body2'], head: [], maxTri: 6500, game_len: 6.6, role: 'sběrač (důlní vůz)' },
  scout: { src: 'military-utility-vehicle', team: ['military-utility-vehicle_body2'], head: [], game_len: 4.2, role: 'průzkumný vůz 4×4' },
  raider: { src: 'dune-buggy', team: ['dune-buggy_body2'], head: [], game_len: 4.6, role: 'pouštní stíhač (buggy + raketové kontejnery na zádi)', extra: 'raider' },
  arty: { src: 'semi-truck', team: ['semi-truck_body2'], head: [], drop: ['trailer', 'trailer_fittings', 'trailer_wheel_1L', 'trailer_wheel_1R', 'trailer_wheel_2L', 'trailer_wheel_2R', 'trailer_wheel_3L', 'trailer_wheel_3R', 'landing_leg_L', 'landing_leg_R', 'door_rear_L', 'door_rear_R'], game_len: 6.6, role: 'raketomet (tahač + raketový blok)', extra: 'arty' },
  aav: { src: 'tracked-infantry-fighting-vehicle', team: ['tracked-infantry-fighting-vehicle_body2'], head: [], drop: ['turret', 'gun', 'hatch_commander', 'hatch_gunner', 'turret_fittings'], pivotFrom: 'turret', tracks: true, game_len: 6.6, role: 'PVO vůz (pásový podvozek + radar + 4 rakety)', extra: 'aav' },
  heli: { src: 'light-helicopter', team: ['skin', 'paint_white'], head: [], spin: { spin: ['main_rotor'], spin2: ['tail_rotor'] }, game_len: 12, role: 'bitevní vrtulník (lehký vrtulník + křidélka s raketami)', extra: 'heli' },
  drone: { src: 'quad-rotor-recon-drone', team: ['recon-drone-set_body2'], head: [], spin: { spin: ['rotor_FL'], spinM1: ['rotor_FR'], spinM2: ['rotor_RL'], spinM3: ['rotor_RR'] }, game_len: 7, role: 'dron' },
  mech: { src: 'tow-truck', team: ['tow-truck_body2'], head: [], game_len: 6.6, role: 'opravárenský vůz (tow truck s jeřábem)' },
  apc: { src: 'tracked-infantry-fighting-vehicle', team: ['tracked-infantry-fighting-vehicle_body2'], head: ['turret'], tracks: true, game_len: 7, role: 'obrněný transportér (IFV)' },
};
// barvy neobarvovaných materiálů (lineární rgb), co tu není, se bere z textury a ztmaví se
const PLAIN = {
  glass: [0.01, 0.02, 0.028], glass_dark: [0.008, 0.016, 0.022], window_glass: [0.01, 0.02, 0.028], lens: [0.01, 0.02, 0.028], periscope: [0.01, 0.02, 0.022],
  tyre: [0.012, 0.012, 0.012], tyre_rubber: [0.012, 0.012, 0.012], rubber: [0.012, 0.012, 0.012], rim: [0.07, 0.07, 0.07], wheel_hub: [0.07, 0.07, 0.07],
  chrome: [0.22, 0.23, 0.24], mirror: [0.05, 0.06, 0.07], metal: [0.1, 0.1, 0.11], dark_metal: [0.04, 0.04, 0.045], skid: [0.03, 0.03, 0.03], exhaust_inner: [0.01, 0.01, 0.01],
  blade: [0.025, 0.025, 0.028], grille: [0.04, 0.04, 0.04],
};
const KEEP = new Set(['lamp', 'beacon', 'red', 'beacon_red', 'nav_red', 'nav_green', 'strobe_white', 'lamp_lens', 'navred_emissive', 'navgreen_emissive']);

// ---------- instalace závislostí (jen do projektu) ----------
const PKG = { name: 'units2-tool', private: true, dependencies: { '@gltf-transform/core': '4.5.1', '@gltf-transform/extensions': '4.5.1', '@gltf-transform/functions': '4.5.1', 'ktx-parse': '2.0.0', meshoptimizer: '1.3.0', three: '0.187.0' } };
function ensureTool() {
  if (fs.existsSync(path.join(TOOL, 'node_modules/@gltf-transform/functions')) && fs.existsSync(path.join(TOOL, 'node_modules/three/examples/jsm/libs/basis/basis_transcoder.wasm'))) return;
  fs.mkdirSync(TOOL, { recursive: true });
  fs.writeFileSync(path.join(TOOL, 'package.json'), JSON.stringify(PKG, null, 2));
  console.log('instaluji závislosti do', path.relative(ROOT, TOOL));
  execFileSync('npm', ['install', '--no-audit', '--no-fund', '--loglevel=error'], { cwd: TOOL, stdio: 'inherit', env: { ...process.env, npm_config_cache: path.join(ROOT, '.cache/npm') } });
}
ensureTool();
const imp = (p) => import(pathToFileURL(path.join(TOOL, 'node_modules', p)).href);
const req = createRequire(path.join(TOOL, 'package.json'));
const { NodeIO, Document } = await imp('@gltf-transform/core/dist/index.js');
const { ALL_EXTENSIONS, KHRMeshQuantization } = await imp('@gltf-transform/extensions/dist/index.js');
const { dequantize, prune, weld, simplify, quantize } = await imp('@gltf-transform/functions/dist/index.js');
const { MeshoptDecoder } = await imp('meshoptimizer/meshopt_decoder.mjs');
const { MeshoptSimplifier } = await imp('meshoptimizer/meshopt_simplifier.js');
await MeshoptDecoder.ready; await MeshoptSimplifier.ready;

// ---------- KTX2 -> RGBA8 (basis transcoder cTFRGBA32 = 13) ----------
const BDIR = path.join(TOOL, 'node_modules/three/examples/jsm/libs/basis');
const BASIS = new Function('require', 'module', '__dirname', fs.readFileSync(path.join(BDIR, 'basis_transcoder.js'), 'utf8') + '\n;return BASIS;')(req, { exports: {} }, BDIR);
const B = await BASIS({ wasmBinary: fs.readFileSync(path.join(BDIR, 'basis_transcoder.wasm')) });
B.initializeBasis();
function decodeKtx2(bytes) {
  const f = new B.KTX2File(new Uint8Array(bytes));
  if (!f.isValid()) throw new Error('KTX2 neplatné');
  const w = f.getWidth(), h = f.getHeight();
  if (!f.startTranscoding()) throw new Error('startTranscoding selhal');
  const dst = new Uint8Array(f.getImageTranscodedSizeInBytes(0, 0, 0, 13));
  if (!f.transcodeImage(dst, 0, 0, 0, 13, 0, -1, -1)) throw new Error('transcodeImage selhal');
  f.close(); f.delete();
  return { w, h, d: dst };
}
const s2l = (c) => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
const l2s = (c) => (c <= 0.0031308 ? c * 12.92 : 1.055 * Math.pow(c, 1 / 2.4) - 0.055);
const lum = (r, g, b) => 0.2126 * r + 0.7152 * g + 0.0722 * b;
function sample(img, u, v) {
  const x = u * img.w - 0.5, y = v * img.h - 0.5;
  const x0 = Math.floor(x), y0 = Math.floor(y), fx = x - x0, fy = y - y0;
  const out = [0, 0, 0];
  for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) {
    const xx = (((x0 + i) % img.w) + img.w) % img.w, yy = (((y0 + j) % img.h) + img.h) % img.h;
    const wgt = (i ? fx : 1 - fx) * (j ? fy : 1 - fy), o = (yy * img.w + xx) * 4;
    for (let c = 0; c < 3; c++) out[c] += s2l(img.d[o + c] / 255) * wgt;
  }
  return out;
}

// ---------- stažení zdrojů ----------
const sha256 = (buf) => crypto.createHash('sha256').update(buf).digest('hex');
async function getSource(id, pin) {
  const url = `${BASE}${id}/v1/lod2.glb`, p = path.join(RAW, id + '.glb');
  fs.mkdirSync(RAW, { recursive: true });
  let buf = fs.existsSync(p) ? fs.readFileSync(p) : null;
  if (buf && pin && sha256(buf) !== pin) { console.log('cache nesedí, stahuji znovu:', id); buf = null; }
  if (!buf) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`HTTP ${r.status} ${url}`);
    buf = Buffer.from(await r.arrayBuffer());
    fs.writeFileSync(p, buf);
  }
  const h = sha256(buf);
  if (pin && h !== pin) throw new Error(`sha256 zdroje ${id} nesedí: ${h} (čekáno ${pin})`);
  return { url, path: p, sha: h, size: buf.length };
}

// ---------- pomocné: extrakce trojúhelníků z GLB ----------
const mulM = (m, x, y, z) => [m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13], m[2] * x + m[6] * y + m[10] * z + m[14]];
const mulN = (m, x, y, z) => { const a = m[0] * x + m[4] * y + m[8] * z, b = m[1] * x + m[5] * y + m[9] * z, c = m[2] * x + m[6] * y + m[10] * z, l = Math.hypot(a, b, c) || 1; return [a / l, b / l, c / l]; };
function ancestors(n) { const a = []; for (let p = n; p; p = p.getParentNode ? p.getParentNode() : null) a.push(p.getName()); return a; }

const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });

// tri = {p:[9], n:[9], c:[9 lineární rgb], cls:'team'|'plain', g:'body'|'head'|spin...}; extras přidávají vlastní
async function loadParts(id, cfg, src) {
  const doc = await io.read(src.path);
  await doc.transform(dequantize());
  const root = doc.getRoot(), texCache = new Map();
  const getImg = (t) => { if (!texCache.has(t)) texCache.set(t, decodeKtx2(t.getImage())); return texCache.get(t); };
  const drop = new Set(cfg.drop || []);
  const spinOf = (names) => { for (const [g, ns] of Object.entries(cfg.spin || {})) if (names.some((x) => ns.includes(x))) return g; return null; };
  const parts = [];
  for (const node of root.listNodes()) {
    const mesh = node.getMesh(); if (!mesh) continue;
    const names = ancestors(node);
    if (names.some((x) => drop.has(x))) continue;
    const g = spinOf(names) || (cfg.head.some((h) => names.includes(h)) ? 'head' : 'body');
    const darkNode = names.some((x) => DARKN.test(x));
    const M = node.getWorldMatrix();
    for (const prim of mesh.listPrimitives()) {
      const mat = prim.getMaterial(), mname = mat ? mat.getName() : '';
      const f = mat ? mat.getBaseColorFactor() : [1, 1, 1, 1], tex = mat ? mat.getBaseColorTexture() : null;
      const pos = prim.getAttribute('POSITION'), nor = prim.getAttribute('NORMAL'), uvA = prim.getAttribute('TEXCOORD_0'), ind = prim.getIndices();
      const n = pos.getCount(), ia = ind ? ind.getArray() : null, nt = (ia ? ia.length : n) / 3;
      const pa = pos.getArray(), na = nor ? nor.getArray() : null, uv = uvA ? uvA.getArray() : null;
      const base = [s2l(f[0]), s2l(f[1]), s2l(f[2])], col = new Float32Array(n * 3);
      if (tex && uv) {
        const img = getImg(tex), acc = new Float32Array(n * 3), cnt = new Uint16Array(n);
        for (let t = 0; t < nt; t++) {
          const v = [0, 1, 2].map((k) => (ia ? ia[t * 3 + k] : t * 3 + k));
          const cu = (uv[v[0] * 2] + uv[v[1] * 2] + uv[v[2] * 2]) / 3, cv = (uv[v[0] * 2 + 1] + uv[v[1] * 2 + 1] + uv[v[2] * 2 + 1]) / 3;
          for (const vi of v) {
            const u0 = uv[vi * 2], v0 = uv[vi * 2 + 1];
            const a = sample(img, u0, v0), b = sample(img, u0 + (cu - u0) * 0.4, v0 + (cv - v0) * 0.4);
            for (let c = 0; c < 3; c++) acc[vi * 3 + c] += a[c] * 0.5 + b[c] * 0.5;
            cnt[vi]++;
          }
        }
        for (let i = 0; i < n; i++) for (let c = 0; c < 3; c++) col[i * 3 + c] = (cnt[i] ? acc[i * 3 + c] / cnt[i] : 1) * base[c];
      } else for (let i = 0; i < n; i++) for (let c = 0; c < 3; c++) col[i * 3 + c] = base[c];
      const P = new Float32Array(n * 3), N = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) {
        const q = mulM(M, pa[i * 3], pa[i * 3 + 1], pa[i * 3 + 2]); P.set(q, i * 3);
        if (na) N.set(mulN(M, na[i * 3], na[i * 3 + 1], na[i * 3 + 2]), i * 3);
      }
      parts.push({ P, N, col, ia, nt, n, mname, g, darkNode, hasN: !!na });
    }
  }
  return { parts, doc, root };
}

// ---------- hlavní převod jedné jednotky ----------
// všechny zdroje tevy.dev mají předek +z (ověřeno: hlaveň tanku, kapota, nos vrtulníku míří na +z), rotace není potřeba
function nodeBoxes(parts, off) { const r = {}; for (const p of parts) { const k = p.g + ':' + p.mname; const b = (r[k] = r[k] || [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]); for (let i = 0; i < p.n; i++) for (let a = 0; a < 3; a++) { const v = p.P[i * 3 + a] - off[a]; b[a] = Math.min(b[a], v); b[a + 3] = Math.max(b[a + 3], v); } } for (const k in r) r[k] = r[k].map((x) => +x.toFixed(2)); return r; }

async function convert(unit, cfg, src, info) {
  const { parts, root } = await loadParts(unit, cfg, src);
  // referenční jas hlavních ploch = medián přes vrcholy týmových materiálů
  const L = [];
  parts.forEach((p) => { if (cfg.team.includes(p.mname)) for (let i = 0; i < p.n; i++) L.push(lum(p.col[i * 3], p.col[i * 3 + 1], p.col[i * 3 + 2])); });
  L.sort((a, b) => a - b);
  const ref = L.length ? L[Math.floor(L.length / 2)] : 1;
  if (process.env.DBG === unit) {
    const buckets = {};
    for (const p of parts) for (let i = 0; i < p.n; i++) { const x = Math.abs(p.P[i * 3]), y = p.P[i * 3 + 1]; const k = (isNaN(x) ? 0 : Math.min(3, Math.floor(x / 0.6))) + '/' + Math.min(4, Math.floor(y / 0.5)) + ' ' + p.mname; const b = (buckets[k] = buckets[k] || [0, 0]); b[0]++; b[1] += lum(p.col[i * 3], p.col[i * 3 + 1], p.col[i * 3 + 2]) / ref; }
    Object.entries(buckets).sort().forEach(([k, b]) => console.log(k.padEnd(40), b[0], (b[1] / b[0]).toFixed(2)));
  }
  const tris = []; // {p,n,c,cls,g}
  const dim = (x) => x;
  for (const p of parts) {
    const isTeamMat = cfg.team.includes(p.mname);
    for (let t = 0; t < p.nt; t++) {
      const v = [0, 1, 2].map((k) => (p.ia ? p.ia[t * 3 + k] : t * 3 + k));
      const P = [], N = [], C = [];
      for (const i of v) { P.push(p.P[i * 3], p.P[i * 3 + 1], p.P[i * 3 + 2]); N.push(p.N[i * 3], p.N[i * 3 + 1], p.N[i * 3 + 2]); C.push(p.col[i * 3], p.col[i * 3 + 1], p.col[i * 3 + 2]); }
      const lt = (lum(C[0], C[1], C[2]) + lum(C[3], C[4], C[5]) + lum(C[6], C[7], C[8])) / 3;
      let cls = 'plain', out = C;
      const cxm = (P[0] + P[3] + P[6]) / 3, cym = (P[1] + P[4] + P[7]) / 3;
      const inTrack = cfg.tracks && Math.abs(cxm) > 1.15 && cym < 1.0;   // pásy a podběh: tmavé
      if (isTeamMat && !p.darkNode && !inTrack && lt >= 0.6 * ref) {
        cls = 'team';
        out = []; for (let k = 0; k < 3; k++) { const l = lum(C[k * 3], C[k * 3 + 1], C[k * 3 + 2]); const tone = Math.min(1, Math.max(0.5, 0.92 * l / ref)); out.push(tone, tone, tone); }
      } else if (cfg.plain && cfg.plain[p.mname]) out = C.map((x, i) => (Array.isArray(cfg.plain[p.mname]) ? cfg.plain[p.mname][i % 3] : x * cfg.plain[p.mname]));
      else if (PLAIN[p.mname]) out = C.map((x, i) => PLAIN[p.mname][i % 3]);
      else if (KEEP.has(p.mname)) out = C;
      else { // tmavý kov: odbarvit a ztmavit (týmové materiály mimo odstín: pásy, kola, hlaveň)
        out = []; for (let k = 0; k < 3; k++) { const l = lum(C[k * 3], C[k * 3 + 1], C[k * 3 + 2]); for (let c = 0; c < 3; c++) out.push((C[k * 3 + c] * 0.45 + l * 0.55) * 0.3); }
      }
      tris.push({ p: P, n: N, c: out, cls, g: p.g });
    }
  }
  // normalizace: bbox přes nezahozené trojúhelníky, střed xz na 0, spodek y na 0
  const mn = [1e9, 1e9, 1e9], mx = [-1e9, -1e9, -1e9];
  tris.forEach((t) => { for (let i = 0; i < 3; i++) for (let k = 0; k < 3; k++) { mn[k] = Math.min(mn[k], t.p[i * 3 + k]); mx[k] = Math.max(mx[k], t.p[i * 3 + k]); } });
  const off = [(mn[0] + mx[0]) / 2, mn[1], (mn[2] + mx[2]) / 2];
  tris.forEach((t) => { for (let i = 0; i < 3; i++) for (let k = 0; k < 3; k++) t.p[i * 3 + k] -= off[k]; });
  const bb = { mn: [mn[0] - off[0], 0, mn[2] - off[2]], mx: [mx[0] - off[0], mx[1] - off[1], mx[2] - off[2]] };
  if (process.env.DBG === unit) console.log('bb', JSON.stringify(bb), 'off', off.map((x) => +x.toFixed(2)), 'node bbox by name:', JSON.stringify(nodeBoxes(parts, off)));
  // pivoty skupin: uzel (ve zdroji) -> světová pozice minus offset; jinak střed půdorysu skupiny
  const pivots = {};
  const nodeByName = (nm) => root.listNodes().find((n) => n.getName() === nm);
  const nodePivot = (nm) => { const n = nodeByName(nm); if (!n) return null; const w = n.getWorldTranslation(); return [w[0] - off[0], w[1] - off[1], w[2] - off[2]]; };
  if (cfg.head.length) pivots.head = nodePivot(cfg.head[0]);
  if (cfg.pivotFrom) pivots.head = nodePivot(cfg.pivotFrom);
  for (const [g, ns] of Object.entries(cfg.spin || {})) pivots[g] = nodePivot(ns[0]);
  const api = makeApi(tris, pivots, bb);
  if (cfg.extra) EXTRAS[cfg.extra](api, bb);
  // skupiny
  const groups = [...new Set(tris.map((t) => t.g))];
  const doc = new Document(); doc.createBuffer('b');
  const matT = doc.createMaterial('team').setBaseColorFactor([1, 1, 1, 1]).setRoughnessFactor(0.85).setMetallicFactor(0.05);
  const matV = doc.createMaterial('vc').setBaseColorFactor([1, 1, 1, 1]).setRoughnessFactor(0.85).setMetallicFactor(0.05);
  const scene = doc.createScene(unit);
  const order = ['body', 'head', 'spin', 'spin2', 'spinM1', 'spinM2', 'spinM3', 'blink'].filter((g) => groups.includes(g));
  const finalPiv = {};
  for (const g of order) {
    const gt = tris.filter((t) => t.g === g);
    let pv = pivots[g];
    if (g === 'body') pv = [0, 0, 0];
    if (!pv) { // střed půdorysu, spodek
      const a = [1e9, 1e9, 1e9], b = [-1e9, -1e9, -1e9];
      gt.forEach((t) => { for (let i = 0; i < 3; i++) for (let k = 0; k < 3; k++) { a[k] = Math.min(a[k], t.p[i * 3 + k]); b[k] = Math.max(b[k], t.p[i * 3 + k]); } });
      pv = [(a[0] + b[0]) / 2, a[1], (a[2] + b[2]) / 2];
    }
    finalPiv[g] = pv.map((x) => +x.toFixed(3));
    const mesh = doc.createMesh(g);
    for (const cls of ['team', 'plain']) {
      const ts = gt.filter((t) => t.cls === cls); if (!ts.length) continue;
      const P = new Float32Array(ts.length * 9), N = new Float32Array(ts.length * 9), C = new Uint8Array(ts.length * 12);
      ts.forEach((t, ti) => {
        for (let i = 0; i < 3; i++) {
          for (let k = 0; k < 3; k++) { P[ti * 9 + i * 3 + k] = t.p[i * 3 + k] - pv[k]; N[ti * 9 + i * 3 + k] = t.n[i * 3 + k]; }
          for (let k = 0; k < 3; k++) C[ti * 12 + i * 4 + k] = Math.round(Math.min(1, Math.max(0, l2s(t.c[i * 3 + k]))) * 255);
          C[ti * 12 + i * 4 + 3] = 255;
        }
      });
      const buf = doc.getRoot().listBuffers()[0];
      const prim = doc.createPrimitive().setMaterial(cls === 'team' ? matT : matV)
        .setAttribute('POSITION', doc.createAccessor().setType('VEC3').setArray(P).setBuffer(buf))
        .setAttribute('NORMAL', doc.createAccessor().setType('VEC3').setArray(N).setBuffer(buf))
        .setAttribute('COLOR_0', doc.createAccessor().setType('VEC4').setArray(C).setNormalized(true).setBuffer(buf));
      mesh.addPrimitive(prim);
    }
    const node = doc.createNode(g).setMesh(mesh).setTranslation(pv);
    scene.addChild(node);
  }
  await doc.transform(weld({ tolerance: 0 }));
  let triCount = 0; doc.getRoot().listMeshes().forEach((m) => m.listPrimitives().forEach((p) => { triCount += p.getIndices().getCount() / 3; }));
  const before = triCount;
  if (cfg.maxTri && triCount > cfg.maxTri) {
    await doc.transform(simplify({ simplifier: MeshoptSimplifier, ratio: cfg.maxTri / triCount, error: 0.01, lockBorder: false }));
    triCount = 0; doc.getRoot().listMeshes().forEach((m) => m.listPrimitives().forEach((p) => { triCount += p.getIndices().getCount() / 3; }));
  }
  await doc.transform(quantize({ quantizePosition: 14, quantizeNormal: 8, quantizeColor: 8, quantizeTexcoord: 12 }), prune());
  const dims = { length_m: +(bb.mx[2] - bb.mn[2]).toFixed(2), width_m: +(bb.mx[0] - bb.mn[0]).toFixed(2), height_m: +bb.mx[1].toFixed(2) };
  const gscale = +(cfg.game_len / dims.length_m).toFixed(3);
  scene.setExtras({ unit, front: '+z', ...dims, game_len_m: cfg.game_len, game_scale: gscale, pivots: finalPiv });
  doc.getRoot().getAsset().generator = 'tools/fetch_units2.mjs (tevy.dev, textury zapečené do barev vrcholů)';
  doc.getRoot().getAsset().copyright = 'CC0 1.0, https://tevy.dev';
  const file = path.join(OUT, unit + '.glb');
  fs.mkdirSync(OUT, { recursive: true });
  const bytes = await io.writeBinary(doc);
  fs.writeFileSync(file, bytes);
  return { file: unit + '.glb', bytes: Buffer.from(bytes), tris: triCount, trisBefore: before, dims, gscale, pivots: finalPiv, nodes: order, srcCopyright: (await io.read(src.path)).getRoot().getAsset().copyright || '' };
}

// ---------- doplňky z primitiv (souřadnice po normalizaci: +z předek, y nahoru, pivot na zemi uprostřed) ----------
function makeApi(tris, pivots, bb) {
  const TEAM = 'team';
  const colOf = (c) => (typeof c === 'string' ? null : c);
  const hex = (h) => [s2l(((h >> 16) & 255) / 255), s2l(((h >> 8) & 255) / 255), s2l((h & 255) / 255)];
  const push = (g, cls, color, p, n) => tris.push({ p, n, c: cls === 'team' ? [0.9, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9] : [...color, ...color, ...color], cls, g });
  const api = {
    // kvádr se středem (x,y,z) a rozměry (sx,sy,sz); col = 'team' | 0xRRGGBB; rx = náklon kolem x (rad), ry = otočení kolem y
    box(g, col, sx, sy, sz, x, y, z, o = {}) {
      const cls = col === TEAM ? 'team' : 'plain', c = col === TEAM ? null : hex(col);
      const hx = sx / 2, hy = sy / 2, hz = sz / 2;
      const faces = [[[1, 0, 0], [[1, -1, -1], [1, 1, -1], [1, 1, 1], [1, -1, 1]]], [[-1, 0, 0], [[-1, -1, 1], [-1, 1, 1], [-1, 1, -1], [-1, -1, -1]]],
        [[0, 1, 0], [[-1, 1, -1], [-1, 1, 1], [1, 1, 1], [1, 1, -1]]], [[0, -1, 0], [[-1, -1, 1], [-1, -1, -1], [1, -1, -1], [1, -1, 1]]],
        [[0, 0, 1], [[1, -1, 1], [1, 1, 1], [-1, 1, 1], [-1, -1, 1]]], [[0, 0, -1], [[-1, -1, -1], [-1, 1, -1], [1, 1, -1], [1, -1, -1]]]];
      const rot = (v) => { let [a, b, d] = v; const cx = Math.cos(o.rx || 0), sx_ = Math.sin(o.rx || 0); [b, d] = [b * cx - d * sx_, b * sx_ + d * cx]; const cz = Math.cos(o.rz || 0), sz_ = Math.sin(o.rz || 0); [a, b] = [a * cz - b * sz_, a * sz_ + b * cz]; const cy = Math.cos(o.ry || 0), sy_ = Math.sin(o.ry || 0); [a, d] = [a * cy + d * sy_, -a * sy_ + d * cy]; return [a, b, d]; };
      for (const [nm, vs] of faces) {
        const V = vs.map((v) => { const r = rot([v[0] * hx, v[1] * hy, v[2] * hz]); return [r[0] + x, r[1] + y, r[2] + z]; }), nr = rot(nm);
        for (const [a, b, d] of [[0, 1, 2], [0, 2, 3]]) push(g, cls, c, [...V[a], ...V[b], ...V[d]], [...nr, ...nr, ...nr]);
      }
    },
    // válec/kužel s osou ve směru osy ax ('x'|'y'|'z'), poloměr r0 (na začátku) a r1 (na konci), délka len, střed (x,y,z)
    cyl(g, col, r0, r1, len, x, y, z, ax = 'z', seg = 10) {
      const cls = col === TEAM ? 'team' : 'plain', c = col === TEAM ? null : hex(col);
      const map = (u, v, w) => (ax === 'z' ? [u, v, w] : ax === 'x' ? [w, u, v] : [u, w, v]);   // (u,v) = průřez, w = podél osy
      const ring = (r, w) => { const a = []; for (let i = 0; i < seg; i++) { const t = (i / seg) * Math.PI * 2; a.push([Math.cos(t) * r, Math.sin(t) * r, w]); } return a; };
      const A = ring(r0, -len / 2), Bv = ring(r1, len / 2), sl = (r0 - r1) / len;
      const nrm = (i) => { const t = (i / seg) * Math.PI * 2; const nz = sl, l = Math.hypot(1, nz); return map(Math.cos(t) / l, Math.sin(t) / l, nz / l); };
      const tr = (q) => { const m = map(q[0], q[1], q[2]); return [m[0] + x, m[1] + y, m[2] + z]; };
      for (let i = 0; i < seg; i++) {
        const j = (i + 1) % seg;
        push(g, cls, c, [...tr(A[i]), ...tr(A[j]), ...tr(Bv[j])], [...nrm(i), ...nrm(j), ...nrm(j)]);
        push(g, cls, c, [...tr(A[i]), ...tr(Bv[j]), ...tr(Bv[i])], [...nrm(i), ...nrm(j), ...nrm(i)]);
        const n1 = map(0, 0, -1), n2 = map(0, 0, 1);
        if (r0 > 0) push(g, cls, c, [...tr([0, 0, -len / 2]), ...tr(A[j]), ...tr(A[i])], [...n1, ...n1, ...n1]);
        if (r1 > 0) push(g, cls, c, [...tr([0, 0, len / 2]), ...tr(Bv[i]), ...tr(Bv[j])], [...n2, ...n2, ...n2]);
      }
    },
    pivot(g, p) { pivots[g] = p; },
    piv(g) { return pivots[g]; },
    mark() { return tris.length; },
    // náklon trojúhelníků přidaných od značky n0 kolem osy x v bodě (py,pz) o úhel ang (záporný = předek nahoru)
    tilt(n0, ang, py, pz) {
      const c = Math.cos(ang), s = Math.sin(ang);
      for (let t = n0; t < tris.length; t++) for (let i = 0; i < 3; i++) {
        const y = tris[t].p[i * 3 + 1] - py, z = tris[t].p[i * 3 + 2] - pz;
        tris[t].p[i * 3 + 1] = py + y * c - z * s; tris[t].p[i * 3 + 2] = pz + y * s + z * c;
        const ny = tris[t].n[i * 3 + 1], nz = tris[t].n[i * 3 + 2];
        tris[t].n[i * 3 + 1] = ny * c - nz * s; tris[t].n[i * 3 + 2] = ny * s + nz * c;
      }
    },
  };
  return api;
}
const DK = 0x24262a, STEEL = 0x555a60, OLV = 0x4a5238;
const EXTRAS = {
  htank(a, bb) {   // boční desky, příďový pancíř, 2. hlaveň (těžký tank je zvětšen v betě ×1,22 podle game_len)
    const w = bb.mx[0], L = bb.mx[2] - bb.mn[2];
    for (const s of [-1, 1]) {
      a.box('body', 'team', 0.1, 0.55, L * 0.62, s * (w + 0.04), 1.12, -0.3);
      a.box('body', DK, 0.12, 0.08, L * 0.64, s * (w + 0.04), 1.42, -0.3);
    }
    a.box('body', 'team', 2.9, 0.7, 0.3, 0, 1.2, bb.mx[2] - 1.15, { rx: 0.6 });
    a.cyl('head', DK, 0.075, 0.075, 3.2, -0.95, 2.35, 1.9, 'z', 8); a.cyl('head', DK, 0.1, 0.1, 0.5, -0.95, 2.35, 3.4, 'z', 8);
    a.box('head', 'team', 0.9, 0.5, 0.3, -0.95, 2.35, 0.55);
  },
  raider(a, bb) {   // dva raketové kontejnery na zádi (head = otočné), sedí na zadní palubě za sedadly
    const y = 0.95, z = -1.0;
    a.pivot('head', [0, y, z]);
    const n0 = a.mark();
    a.cyl('head', DK, 0.34, 0.34, 0.12, 0, y + 0.06, z, 'y', 12);
    for (const s of [-1, 1]) {
      a.box('head', OLV, 0.44, 0.44, 1.3, s * 0.34, y + 0.4, z);
      a.box('head', 'team', 0.46, 0.08, 1.32, s * 0.34, y + 0.66, z);
      for (let t = 0; t < 2; t++) a.cyl('head', DK, 0.09, 0.09, 0.05, s * 0.34 + (t ? 0.12 : -0.12), y + 0.4, z + 0.67, 'z', 8);
    }
    a.tilt(n0, -0.35, y + 0.4, z);
  },
  arty(a, bb) {   // raketový blok na rámu tahače za kabinou (head), mířící přes kabinu
    const y = 1.2, z = -2.6;
    a.pivot('head', [0, y, z]);
    const n0 = a.mark();
    a.cyl('head', DK, 0.95, 0.95, 0.2, 0, y + 0.1, z, 'y', 14);
    a.box('head', OLV, 2.0, 1.1, 3.6, 0, y + 0.85, z);
    a.box('head', 'team', 2.02, 0.12, 3.62, 0, y + 1.45, z);
    for (let i = 0; i < 12; i++) a.cyl('head', DK, 0.15, 0.15, 0.06, -0.72 + (i % 6) * 0.29, y + (i < 6 ? 1.1 : 0.6), z + 1.82, 'z', 8);
    a.tilt(n0, -0.4, y + 0.3, z);
  },
  aav(a, bb) {   // otočná věž: radar a čtyři rakety (souřadnice absolutní, ve věži kolem pivotu hlavy)
    const p = a.piv('head'), y0 = p[1], z0 = p[2];
    a.cyl('head', DK, 0.85, 0.85, 0.3, 0, y0 + 0.12, z0, 'y', 14);
    a.box('head', OLV, 1.5, 0.75, 1.5, 0, y0 + 0.65, z0);
    a.box('head', 'team', 1.52, 0.1, 1.52, 0, y0 + 1.06, z0);
    a.cyl('head', DK, 0.05, 0.05, 0.9, 0, y0 + 1.5, z0 - 0.5, 'y', 6);
    a.cyl('head', 0x8a8e92, 0.75, 0.0, 0.18, 0, y0 + 2.1, z0 - 0.5, 'z', 14);
    for (const s of [-1, 1]) for (const v of [0, 1]) {
      a.box('head', 'team', 0.38, 0.38, 1.8, s * 0.82, y0 + 0.7 + v * 0.45, z0 + 0.3);
      a.cyl('head', 0xcfd2d6, 0.12, 0.0, 0.4, s * 0.82, y0 + 0.7 + v * 0.45, z0 + 1.4, 'z', 8);
    }
  },
  heli(a, bb) {   // křidélka s raketovými kontejnery a kulomet pod nosem (kabina je kolem z = 2,8)
    for (const s of [-1, 1]) {
      a.box('body', DK, 1.3, 0.08, 0.6, s * 1.6, 1.3, 2.7);
      a.box('body', OLV, 0.36, 0.36, 1.4, s * 2.15, 1.12, 2.8);
      a.box('body', 'team', 0.38, 0.07, 1.42, s * 2.15, 1.32, 2.8);
      a.cyl('body', DK, 0.1, 0.1, 0.05, s * 2.15, 1.12, 3.52, 'z', 8);
    }
    a.cyl('body', DK, 0.045, 0.045, 1.0, 0, 0.62, bb.mx[2] - 0.5, 'z', 6);
    a.box('body', DK, 0.22, 0.22, 0.34, 0, 0.7, bb.mx[2] - 1.15);
  },
};

// ---------- hlavní program ----------
const args = process.argv.slice(2), flags = args.filter((x) => x.startsWith('--')), want = args.filter((x) => !x.startsWith('--'));
const todo = Object.keys(UNITS).filter((u) => !want.length || want.includes(u));
const srcs = {};
for (const id of [...new Set(todo.map((u) => UNITS[u].src))]) {
  srcs[id] = await getSource(id, flags.includes('--pin') ? null : SHAS[id]);
  if (flags.includes('--pin')) console.log(`${id}: ${srcs[id].sha}`);
}
if (flags.includes('--pin')) process.exit(0);
for (const u of todo) if (!SHAS[UNITS[u].src]) throw new Error('chybí sha256 pro ' + UNITS[u].src);

const mpath = path.join(OUT, 'MANIFEST.json');
const old = fs.existsSync(mpath) ? JSON.parse(fs.readFileSync(mpath, 'utf8')) : { files: [] };
const entries = old.files.filter((f) => !todo.includes(f.unit));
let total = 0;
for (const u of todo) {
  const cfg = UNITS[u], src = srcs[cfg.src];
  if (flags.includes('--info')) { const { parts } = await loadParts(u, cfg, src); console.log(u, parts.length, 'primitiv, mat:', [...new Set(parts.map((p) => p.mname))].join(',')); continue; }
  const r = await convert(u, cfg, src);
  const prev = old.files.find((f) => f.unit === u);
  entries.push({
    file: r.file, unit: u, role: cfg.role, source_id: cfg.src, source_url: src.url, source_sha256: src.sha, source_size: src.size,
    sha256: sha256(r.bytes), size: r.bytes.length, triangles: r.tris, triangles_source: r.trisBefore,
    license: 'CC0 1.0 (podle README a LICENSE repozitáře iruizsalinas/tevy a asset.copyright v GLB: „' + (r.srcCopyright || 'CC0 1.0, https://tevy.dev') + '“; autor neuveden)',
    author: 'neuveden (tevy.dev)', downloaded: prev && prev.source_sha256 === src.sha ? prev.downloaded : TODAY,
    length_m: r.dims.length_m, width_m: r.dims.width_m, height_m: r.dims.height_m, front: '+z', game_len_m: cfg.game_len, game_scale: r.gscale,
    nodes: r.nodes, pivots: r.pivots, modifications: 'meshopt/KTX2 rozbaleno, textury zapečené do barev vrcholů (COLOR_0, sRGB), hlavní plochy = materiál team s odstínem, ostatní tmavé; geometrie sloučena do uzlů body/head/spin*; doplňky z primitiv' + (cfg.maxTri ? '; zjednodušeno na ' + cfg.maxTri + ' tri' : ''),
  });
  total += r.bytes.length;
  console.log(`${u.padEnd(7)} ${String(r.tris).padStart(5)} tri (zdroj ${r.trisBefore})  ${(r.bytes.length / 1024).toFixed(0).padStart(4)} kB  ${r.dims.length_m}x${r.dims.width_m}x${r.dims.height_m} m  hra ×${r.gscale}  uzly: ${r.nodes.join(',')}`);
}
if (!flags.includes('--info')) {
  entries.sort((a, b) => a.unit.localeCompare(b.unit));
  fs.writeFileSync(mpath, JSON.stringify({ generated: TODAY, tool: 'tools/fetch_units2.mjs', note: 'COLOR_0 je sRGB; materiál team = odstín k vynásobení barvou týmu, vc = skutečné barvy. Kontrakt v hlavičce tools/fetch_units2.mjs.', files: entries }, null, 2) + '\n');
  const sum = entries.reduce((s, f) => s + f.size, 0);
  console.log(`celkem ${(sum / 1048576).toFixed(2)} MB, ${entries.length} modelů`);
}
