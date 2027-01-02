// Beta2 – worker vektorových vrstev Mapy Prahy (modulový worker): stažení a dekódování dlaždic L1 (budovy PBD1, OSM a stromy PVT1),
// stavba geometrie a rastrů mimo hlavní vlákno. Výsledky jdou zpět jako typovaná pole (transferable), hlavní vlákno z nich jen skládá
// BufferGeometry a kopíruje rastry do textur (32-svet: W2.addLayer, 33-svet-budovy, 34-svet-vrstvy).
// Dekodéry jsou referenční pipeline/js/*.js (jediný zdroj pravdy, testy pipeline je ověřují proti Pythonu), triangulace = Earcut z Three.js (ShapeUtils).
// Zprávy (hlavní vlákno -> worker):
//   {id, op:'bld',   lev, url, q}                       budovy RÚIAN: lev 0 = jen rastr (přehled), 1 = + zjednodušené bloky, 2 = + plná geometrie (fasády, atiky, technika)
//                                                       ipr = URL dlaždice střech IPR (PIR1) nebo null: v plné LOD střechy a profil stěn z IPR (bldGeomIpr)
//   {id, op:'osm',   lev, url, ter, river, q, brj}      OSM: rastr ploch (přehled 64², detail 512² od lev 1), silnice/tratě/potoky, mosty, voda, OSM budovy navíc (lev 2);
//                                                       brj = URL data/bridges/bridges.json (výšky mostovek a ramp podle OSM id, jinak odhad z DMR)
//   {id, op:'trees', urls:[ipr|null, osm|null], osm, ter, q}   stromy IPR + OSM (jen v paměti dohromady) + procedurální výplň lesů
// ter = {l1:url|null, l3:[4× url|null]} terén pro výšky (L3 2 m kde je, jinak L1 10 m; stejné dělení čtverců jako síť terénu v 32-svet).
// Souřadnice geometrie: x, z lokálně k rohu dlaždice (tx*1280, tz*1280), y v m n. m.; mesh dostane polohu rohu (přesnost float32 i 20 km od počátku).
// Barvy ve vrcholech jsou sRGB bajty (převod na lineární v shaderu), rastry jsou lineární a premultiplikované (a = síla tónu).
import '../../pipeline/js/buildings_decode.js';
import '../../pipeline/js/vector_decode.js';
import '../../pipeline/js/terrain_decode.js';
import '../../pipeline/js/ipr_roofs_decode.js';
import { ShapeUtils, Vector2 } from '../../vendor/three-0.187.0/three.core.js';

const T = 1280, OVR = 64, DR = 512;   // dlaždice (m), rastr přehledu (20 m/px), detailní rastr (2,5 m/px)
const G = globalThis;

// ---------- drobnosti ----------
function hh(a, b, c) {
  let h = Math.imul(a | 0, 374761393) + Math.imul(b | 0, 668265263) + Math.imul(c | 0, 1274126177);
  h = Math.imul(h ^ (h >>> 15), 2246822519); h = Math.imul(h ^ (h >>> 13), 3266489917);
  return (h ^ (h >>> 16)) >>> 0;
}
function h01(a, b, c) { return hh(a, b, c) / 4294967296; }
function lin(v) { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }
function hex3(x) { return [(x >> 16) & 255, (x >> 8) & 255, x & 255]; }
function mixc(a, b, t) { return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]; }
const SAND = hex3(0xd9b67c);

// rostoucí typovaná pole
class Arr {
  constructor(C, n) { this.C = C; this.a = new C(n || 1024); this.n = 0; }
  need(k) { if (this.n + k > this.a.length) { let m = this.a.length * 2; while (m < this.n + k) m *= 2; const b = new this.C(m); b.set(this.a.subarray(0, this.n)); this.a = b; } }
  out() { return this.a.slice(0, this.n); }
}
// geometrie: pozice f32×3, normála i8×3, barva u8×4 (sRGB + bajt materiálu), volitelně fac f32×4, index u32
class Geo {
  constructor(fac, ar) {
    this.p = new Arr(Float32Array, 4096); this.nm = new Arr(Int8Array, 4096); this.c = fac === null ? null : new Arr(Uint8Array, 4096);
    this.f = fac ? new Arr(Float32Array, 4096) : null; this.r = ar ? new Arr(Float32Array, 4096) : null; this.i = new Arr(Uint32Array, 4096); this.nv = 0;
  }
  v(x, y, z, nx, ny, nz, col, ma, f0, f1, f2, f3) {
    const p = this.p; p.need(3); p.a[p.n++] = x; p.a[p.n++] = y; p.a[p.n++] = z;
    const n = this.nm; n.need(3); n.a[n.n++] = Math.round(nx * 127); n.a[n.n++] = Math.round(ny * 127); n.a[n.n++] = Math.round(nz * 127);
    if (this.c) { const c = this.c; c.need(4); c.a[c.n++] = col[0]; c.a[c.n++] = col[1]; c.a[c.n++] = col[2]; c.a[c.n++] = ma; }
    if (this.f) { const f = this.f; f.need(4); f.a[f.n++] = f0; f.a[f.n++] = f1; f.a[f.n++] = f2; f.a[f.n++] = f3; }
    return this.nv++;
  }
  ar(a, b, c, d) { const r = this.r; r.need(4); r.a[r.n++] = a; r.a[r.n++] = b; r.a[r.n++] = c; r.a[r.n++] = d; }
  mark() { return [this.p.n, this.nm.n, this.c ? this.c.n : 0, this.f ? this.f.n : 0, this.r ? this.r.n : 0, this.i.n, this.nv]; }   // stav pro návrat po chybě
  undo(m) { this.p.n = m[0]; this.nm.n = m[1]; if (this.c) this.c.n = m[2]; if (this.f) this.f.n = m[3]; if (this.r) this.r.n = m[4]; this.i.n = m[5]; this.nv = m[6]; }
  t(a, b, c) { const i = this.i; i.need(3); i.a[i.n++] = a; i.a[i.n++] = b; i.a[i.n++] = c; }
  out(tr) {
    if (!this.nv) return null;
    const o = { pos: this.p.out(), nrm: this.nm.out(), idx: this.i.out(), nv: this.nv };
    if (this.c) o.col = this.c.out(); if (this.f) o.fac = this.f.out(); if (this.r) o.ar = this.r.out();
    for (const k in o) if (o[k] && o[k].buffer) tr.push(o[k].buffer);
    return o;
  }
}

// ---------- terén (výšky pro silnice, vodu, stromy) ----------
const TC = new Map();
function terTile(url) {
  if (!url) return Promise.resolve(null);
  let p = TC.get(url);
  if (!p) {
    p = fetch(url).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer(); })
      .then(b => G.PPTerrainDecode.decodeTile(b)).then(t => ({ h: t.heights, n: t.nx, step: t.step, x0: t.x0, z0: t.z0 })).catch(() => null);
    TC.set(url, p);
    if (TC.size > 40) TC.delete(TC.keys().next().value);
  }
  return p;
}
function sampleT(t, x, z) {
  const c = t.n - 1;
  let gx = (x - t.x0) / t.step, gz = (z - t.z0) / t.step;
  gx = gx < 0 ? 0 : gx > c ? c : gx; gz = gz < 0 ? 0 : gz > c ? c : gz;
  const i = Math.min(c - 1, Math.floor(gx)), j = Math.min(c - 1, Math.floor(gz)), fc = gx - i, fr = gz - j, n = t.n, h = t.h, o = j * n + i;
  const a = h[o], b = h[o + 1], cc = h[o + n], d = h[o + n + 1];
  if (a !== a || b !== b || cc !== cc || d !== d) return NaN;
  // stejné dělení čtverce jako síť terénu (úhlopříčka (i,j)-(i+1,j+1))
  return fr >= fc ? a + (d - cc) * fc + (cc - a) * fr : a + (b - a) * fc + (d - b) * fr;
}
async function heightFn(ter, tx, tz) {
  const l1 = await terTile(ter && ter.l1);
  const l3 = await Promise.all(((ter && ter.l3) || [null, null, null, null]).map(terTile));
  const ox = tx * T, oz = tz * T;
  // hl(x, z) v lokálních souřadnicích dlaždice
  return function (x, z) {
    const ix = x < 640 ? 0 : 1, iz = z < 640 ? 0 : 1, t3 = l3[ix + 2 * iz];
    let h = t3 ? sampleT(t3, x + ox, z + oz) : NaN;
    if (h !== h && l1) h = sampleT(l1, x + ox, z + oz);
    return h === h ? h : 200;
  };
}
function normalAt(hl, x, z, out) {
  const e = 2, dx = (hl(x + e, z) - hl(x - e, z)) / (2 * e), dz = (hl(x, z + e) - hl(x, z - e)) / (2 * e);
  const l = Math.hypot(dx, 1, dz); out[0] = -dx / l; out[1] = 1 / l; out[2] = -dz / l; return out;
}

// ---------- polygony: triangulace, ořez, rastr ----------
function ringArea(r) { let a = 0; const n = r.length / 2; for (let i = 0; i < n; i++) { const j = (i + 1) % n; a += r[2 * i] * r[2 * j + 1] - r[2 * j] * r[2 * i + 1]; } return a / 2; }
function dedupe(r) {   // bez opakovaných bodů (i první = poslední), do 1 cm
  const o = []; const n = r.length / 2;
  for (let i = 0; i < n; i++) { const x = r[2 * i], z = r[2 * i + 1], m = o.length; if (m && Math.abs(o[m - 2] - x) < 0.01 && Math.abs(o[m - 1] - z) < 0.01) continue; o.push(x, z); }
  while (o.length >= 4 && Math.abs(o[0] - o[o.length - 2]) < 0.01 && Math.abs(o[1] - o[o.length - 1]) < 0.01) o.length -= 2;
  return o;
}
// trojúhelníky (indexy do spojených kruhů outer + holes), cb(ax,az,bx,bz,cx,cz) – orientace sjednocená (CCW při pohledu shora = normála +y)
function triangulate(outer, holes, cb) {
  const vs = [], hv = [];
  const all = [outer].concat(holes);
  for (const r of all) { const a = []; for (let i = 0; i < r.length; i += 2) a.push(new Vector2(r[i], r[i + 1])); vs.push(a); }
  for (let k = 1; k < vs.length; k++) hv.push(vs[k]);
  let faces;
  try { faces = ShapeUtils.triangulateShape(vs[0], hv); } catch (e) { return 0; }
  const flat = []; for (const a of vs) for (const v of a) flat.push(v);
  for (const f of faces) {
    const a = flat[f[0]], b = flat[f[1]], c = flat[f[2]];
    if (!a || !b || !c) continue;
    const cr = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);   // > 0: v (x,z) kladně = při pohledu shora po směru hodin
    if (cr > 0) cb(a.x, a.y, c.x, c.y, b.x, b.y); else cb(a.x, a.y, b.x, b.y, c.x, c.y);
  }
  return faces.length;
}
// ořez kruhu polorovinou k0 + kx*x + kz*z <= 0 (Sutherland-Hodgman)
function clipHP(r, k0, kx, kz) {
  const n = r.length / 2, o = [];
  if (!n) return o;
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n, ax = r[2 * i], az = r[2 * i + 1], bx = r[2 * j], bz = r[2 * j + 1];
    const da = k0 + kx * ax + kz * az, db = k0 + kx * bx + kz * bz;
    if (da <= 0) o.push(ax, az);
    if ((da <= 0) !== (db <= 0)) { const t = da / (da - db); o.push(ax + (bx - ax) * t, az + (bz - az) * t); }
  }
  return o;
}
// řádkové vyplnění polygonu (sudý-lichý, všechny kruhy dohromady) do mřížky R×R přes dlaždici; cb(řádek, x0, x1) včetně
function scanFill(rings, R, cb) {
  const s = R / T;
  let zmin = 1e9, zmax = -1e9;
  for (const r of rings) for (let i = 1; i < r.length; i += 2) { if (r[i] < zmin) zmin = r[i]; if (r[i] > zmax) zmax = r[i]; }
  const r0 = Math.max(0, Math.ceil(zmin * s - 0.5)), r1 = Math.min(R - 1, Math.floor(zmax * s - 0.5));
  const xs = [];
  for (let row = r0; row <= r1; row++) {
    const zc = (row + 0.5) / s; xs.length = 0;
    for (const r of rings) {
      const n = r.length / 2;
      for (let i = 0; i < n; i++) {
        const j = (i + 1) % n, z0 = r[2 * i + 1], z1 = r[2 * j + 1];
        if ((z0 <= zc) !== (z1 <= zc)) { const x0 = r[2 * i], x1 = r[2 * j]; xs.push(x0 + (zc - z0) * (x1 - x0) / (z1 - z0)); }
      }
    }
    if (xs.length < 2) continue;
    xs.sort((a, b) => a - b);
    for (let k = 0; k + 1 < xs.length; k += 2) {
      const a = Math.max(0, Math.ceil(xs[k] * s - 0.5)), b = Math.min(R - 1, Math.floor(xs[k + 1] * s - 0.5));
      if (a <= b) cb(row, a, b);
    }
  }
}
function pip(rings, x, z) {   // bod v polygonu (sudý-lichý přes všechny kruhy)
  let ins = false;
  for (const r of rings) {
    const n = r.length / 2;
    for (let i = 0, j = n - 1; i < n; j = i++) {
      const xi = r[2 * i], zi = r[2 * i + 1], xj = r[2 * j], zj = r[2 * j + 1];
      if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) ins = !ins;
    }
  }
  return ins;
}
function dp(r, eps) {   // Douglas-Peucker uzavřeného kruhu
  const n = r.length / 2; if (n <= 4) return r;
  const keep = new Uint8Array(n); keep[0] = 1;
  let far = 0, fd = -1; for (let i = 1; i < n; i++) { const d = (r[2 * i] - r[0]) ** 2 + (r[2 * i + 1] - r[1]) ** 2; if (d > fd) { fd = d; far = i; } }
  keep[far] = 1;
  const st = [[0, far], [far, n]];
  while (st.length) {
    const [a, b] = st.pop(), bi = b % n, ax = r[2 * a], az = r[2 * a + 1], bx = r[2 * bi], bz = r[2 * bi + 1], L = Math.hypot(bx - ax, bz - az) || 1e-9;
    let m = -1, md = eps;
    for (let i = a + 1; i < b; i++) { const d = Math.abs((bx - ax) * (az - r[2 * i + 1]) - (ax - r[2 * i]) * (bz - az)) / L; if (d > md) { md = d; m = i; } }
    if (m >= 0) { keep[m] = 1; st.push([a, m], [m, b]); }
  }
  const o = []; for (let i = 0; i < n; i++) if (keep[i]) o.push(r[2 * i], r[2 * i + 1]);
  return o.length >= 6 ? o : r;
}

// ---------- palety ----------
// plochy (OSM areas cls) + voda 40, silnice 41, tratě 42: [sRGB, síla]
const LU = {   // V1 „vyprahlá Praha“: tráva slámová/olivová, les tmavě olivový, pole světlá hlína, zástavba a beton neutrální šedá
  1: [0x4d6234, .8], 2: [0x6f7f42, .62], 3: [0x808a48, .45], 4: [0xb2a65c, .46], 5: [0xcdb98a, .36], 6: [0x7f8a44, .52], 7: [0x8f8a52, .5],
  8: [0x81905a, .5], 9: [0x5f6e44, .58], 10: [0x8c8c88, .46], 11: [0xa8a08a, .36], 12: [0x9a9690, .42], 13: [0xa8a496, .28], 14: [0x7d8f4a, .52],
  15: [0x727843, .58], 16: [0x5f7056, .58], 17: [0xc3b896, .3], 18: [0x75726c, .55], 19: [0x98957f, .32], 20: [0x7e7c78, .46], 21: [0xa9a06c, .3],
  22: [0x6f6d67, .62], 23: [0xa9a498, .3], 24: [0xafaba2, .58], 25: [0x9d998c, .34], 40: [0x2c464c, .92], 41: [0x4f4c48, .85], 42: [0x5f5447, .7]
};
const LUL = new Float32Array(256 * 4);   // lineární premultiplikované
for (const k in LU) { const c = hex3(LU[k][0]), a = LU[k][1]; LUL[k * 4] = lin(c[0]) * a; LUL[k * 4 + 1] = lin(c[1]) * a; LUL[k * 4 + 2] = lin(c[2]) * a; LUL[k * 4 + 3] = a; }
function clsToRGBA(cls, R) {
  const o = new Uint8Array(R * R * 4);
  for (let i = 0; i < R * R; i++) { const k = cls[i] * 4; if (!LUL[k + 3]) continue; o[4 * i] = Math.round(LUL[k] * 255); o[4 * i + 1] = Math.round(LUL[k + 1] * 255); o[4 * i + 2] = Math.round(LUL[k + 2] * 255); o[4 * i + 3] = Math.round(LUL[k + 3] * 255); }
  return o;
}
function downRGBA(cls, R, road, out) {   // průměr bloků (R/OVR)² do OVR², silnice přes plochy
  const b = R / OVR, inv = 1 / (b * b);
  for (let j = 0; j < OVR; j++) for (let i = 0; i < OVR; i++) {
    let r = 0, g = 0, bl = 0, a = 0;
    for (let y = 0; y < b; y++) for (let x = 0; x < b; x++) {
      const p = (j * b + y) * R + i * b + x; let k = cls[p] * 4;
      if (road && road[p]) k = road[p] * 4;
      r += LUL[k]; g += LUL[k + 1]; bl += LUL[k + 2]; a += LUL[k + 3];
    }
    const o = 4 * (j * OVR + i);
    out[o] = Math.round(r * inv * 255); out[o + 1] = Math.round(g * inv * 255); out[o + 2] = Math.round(bl * inv * 255); out[o + 3] = Math.round(a * inv * 255);
  }
  return out;
}

// ---------- budovy (PBD1) ----------
// fasádní třída (FACADE_GLSL ve 40-budovy): 1 panelák, 2 dům, 3 hala, 4 občanská; 0 bez oken
const PANEL = new Set([4, 41, 43]);
function bclass(R, i) {
  const vy = R.vyuziti[i], kon = R.konstrukce[i], rok = R.rok[i], pod = R.podlazi[i];
  if (PANEL.has(kon) || (vy === 6 && rok >= 1958 && rok <= 1994 && pod >= 6)) return 1;
  if (vy === 3 || vy === 6 || vy === 7 || vy === 8 || vy === 2 || vy === 11 || vy === 30) return 2;
  if (vy === 1 || vy === 12 || vy === 13 || vy === 16 || vy === 4 || vy === 21 || vy === 29 || vy === 28) return 3;
  if (vy === 18) return 0;
  if (vy === 19 || vy === 17) return pod >= 2 ? 4 : 3;
  if (vy === 0) return pod >= 2 ? 2 : 0;
  return 4;
}
const WP = {   // stěny: palety podle období a využití (sRGB)
  hist: [0xe2c48a, 0xe9d7a6, 0xd9ab8c, 0xcdd4bb, 0xe8dcc6, 0xd8b98f, 0xefe2c0, 0xe6c7b0, 0xd5c9a5, 0xc9b9a0],
  inter: [0xece6da, 0xe2ddd2, 0xd9d2c3, 0xe8dfcb, 0xd2cbbb],
  panel: [0xd4d1c8, 0xc9c4b6, 0xbcc1c3, 0xe1d2a6, 0xd8c1ae, 0xc6d2be, 0xd0d6dd, 0xe3dcc8],
  soc: [0xcfc7b8, 0xbdb6a8, 0xd6cbb2, 0xc4b9a2, 0xb7b2a8],
  new: [0xf0ece4, 0xe4e1da, 0xcfcbc3, 0x9c9a96, 0xe8dbc1, 0xd9d4cb],
  house: [0xf1e6cf, 0xe9dcc0, 0xf3ecd8, 0xe8d5a8, 0xf0d78f, 0xe6bb8f, 0xd9e2c0, 0xefcabf, 0xe4d8c4],
  ind: [0xa9adb0, 0x9aa2a6, 0xb8b2a4, 0x8e98a0, 0xc0baac, 0xaaa294, 0x93a69b, 0x8d9db2, 0xb08f78, 0xc8cdc4],
  civ: [0xe0d6c2, 0xd2ccc0, 0xe6dccb, 0xc8c3ba, 0xd8cdb6]
};
const RP = {
  tile: [0xa5482f, 0x8c3c28, 0xb05a36, 0x96543a, 0x9d4a32],
  house: [0xa5482f, 0x8c3c28, 0x50504e, 0x5a5a58, 0x6b4a3a, 0x7a5a44, 0xb05a36],
  flat: [0x6f6b66, 0x7e7d78, 0x8a857c, 0x5f5b56, 0x9a9284, 0x74706a],
  ind: [0x9fa09b, 0x8e9499, 0xa8a49a, 0x7d7f80, 0x8aa097, 0x7f93a8, 0xa87a62, 0xc4c8c0],
  copper: 0x6f9a86
};
// v13.15 fasády: paleta podle oblasti a třídy. Historické jádro (HIST: Staré Město, Malá Strana, Hradčany) = pražské pastely (okr, lososová,
// světle zelená, lomená bílá, šedomodrá, žlutá „Marie Terezie“), činžáky mimo jádro tlumené omítky, paneláky šedobéžové (štíty barevně podle hashe),
// vily teplé světlé, průmysl šedý/cihlový. Vše vybledlé pískem (posun k SAND a menší sytost). Jen z dat budovy a hashe (žádná náhoda).
// FAC2 = false (window.__noFacade2, op bld/battle nofac2) = paleta a varianty stěn před v13.15 (srovnávací snímky).
const WP2 = {
  histP: [0xdca850, 0xe0906c, 0xaac890, 0xe8dcc0, 0x98b0c4, 0xe8b830, 0xe0a898, 0xd8bc78, 0xd89868, 0xc0c890, 0xdcc498, 0xa8bca8, 0xeee4cc],
  cinz: [0xcdb48c, 0xc4b090, 0xc9a48c, 0xb4b89a, 0xc4beb2, 0xcfb47c, 0xb4aa9c, 0xc8aa9c, 0xbcb088, 0xb0b4ac],
  panel: [0xcfc8ba, 0xc6beae, 0xd6ccb8, 0xbdb8ac, 0xd3c4aa, 0xc9c4b6, 0xc2bcae, 0xd8cebc],
  house: [0xf0e0c0, 0xe8d4b0, 0xf2e6cc, 0xe6c88e, 0xecc870, 0xe2aa80, 0xcedcaa, 0xecbcaa, 0xe2d2b6, 0xd6cab8, 0xcbb08c],
  ind: [0xa9adb0, 0x9aa2a6, 0xb8b2a4, 0x8e98a0, 0xc0baac, 0xaaa294, 0x93a69b, 0xa8644c, 0x9c5c46, 0xb08f78, 0xc8cdc4],
  inter: [0xe6dcc6, 0xdcd2bc, 0xd4c8ae, 0xe2d4b4, 0xc8c4b4, 0xd8ccb8, 0xe0d8c8],
  civ: [0xd8c8a8, 0xcfc2a8, 0xd4bc9c, 0xc4c0b0, 0xdcd0b4, 0xc8b8a0, 0xbcbcb4, 0xd0c0a0],
  soc: [0xcfc2a8, 0xbcb2a0, 0xd2c4a4, 0xc0b49a, 0xb4ae9e, 0xc8bca4, 0xc4c4bc]
};
const PACC = [0xc4704c, 0xd8a83c, 0x6fa4a2, 0x9cac5c, 0x7494c0, 0xb4604e, 0xcc9460, 0x84a070];   // štíty a pruhy paneláků (sRGB, tlumené)
let FAC2 = true, BHIST = false;   // BHIST: poslední bldGeom je v historickém jádru (světová poloha středu budovy)
function histAt(x, z) { return x > -1300 && x < 1900 && z > -11800 && z < -10300 && HIST.some(P => pipF(P, x, z)); }
function fadeC(c, s, d) {   // vyblednutí: menší sytost (d) a posun k písku (s)
  const l = 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2];
  return mixc(mixc(c, [l, l, l], d), SAND, s);
}
// zdobný činžák (fc 2): staré domy a domy v jádru → římsy mezi patry, kamenný sokl; nese se v bitu 1 varianty stěny (shader fFacade, bldMods)
function ornOf(R, i, fc) {
  if (!FAC2 || fc !== 2) return false;
  const rok = R.rok[i], pod = R.podlazi[i];
  return (rok > 0 && rok < 1919) || (!rok && pod >= 3) || (BHIST && (!rok || rok < 1950) && pod >= 2);
}
function sdOf(hs, k, ri, fc, orn) { const s = (hs + k * 7 + ri * 131) & 3; return FAC2 && fc === 2 ? (s & 1) | (orn ? 2 : 0) : s; }
function wallCol(R, i, fc, hs) {
  const rok = R.rok[i], vy = R.vyuziti[i];
  let pal;
  if (!FAC2) {
    if (fc === 3) pal = WP.ind;
    else if (fc === 1) pal = WP.panel;
    else if (vy === 7 || vy === 8 || vy === 2) pal = WP.house;
    else if (rok && rok < 1919) pal = WP.hist;
    else if (!rok) pal = R.podlazi[i] >= 3 ? WP.hist : WP.house;
    else if (rok < 1949) pal = WP.inter;
    else if (rok < 1991) pal = fc === 4 ? WP.civ : WP.soc;
    else pal = WP.new;
    if (fc === 4 && rok && rok < 1919) pal = WP.hist;
    const c = hex3(pal[hs % pal.length]);
    const k = 0.93 + 0.12 * ((hs >>> 8) & 255) / 255;
    return mixc([c[0] * k, c[1] * k, c[2] * k], SAND, 0.08 + 0.12 * ((hs >>> 16) & 255) / 255).map(v => Math.min(255, Math.round(v)));
  }
  const old = !rok || rok < 1950, hist = BHIST && old && fc !== 1 && fc !== 3;
  let s = 0.12, d = 0.14;   // posun k písku, odbarvení
  let k = 0.94 + 0.1 * ((hs >>> 8) & 255) / 255;
  // d < 0 = sytější než paleta: světlé omítky jinak tonemapping a GRADE (sytost 0,72 ve světlech) vybělí do šeda
  if (hist) { pal = WP2.histP; s = 0.04; d = -0.3; k -= 0.07; }   // pastely o něco tmavší
  else if (fc === 3) { pal = WP2.ind; s = 0.12; d = 0.05; }
  else if (fc === 1) { pal = WP2.panel; s = 0.1; d = -0.1; k -= 0.03; }
  else if (vy === 7 || vy === 8 || vy === 2) { pal = WP2.house; s = 0.06; d = -0.15; k -= 0.04; }
  else if ((rok && rok < 1919) || (!rok && R.podlazi[i] >= 3)) { pal = WP2.cinz; s = 0.06; d = -0.2; k -= 0.05; }
  else if (!rok) { pal = WP2.house; d = -0.1; }
  else if (rok < 1949) { pal = WP2.inter; s = 0.08; d = -0.1; k -= 0.03; }
  else if (rok < 1991) { pal = fc === 4 ? WP2.civ : WP2.soc; d = -0.1; k -= 0.05; }
  else { pal = WP.new; s = 0.08; d = -0.05; }
  if (fc === 4 && rok && rok < 1919 && !hist) { pal = WP2.cinz; d = -0.2; }
  const c = hex3(pal[hs % pal.length]);
  return fadeC([c[0] * k, c[1] * k, c[2] * k], s + 0.08 * ((hs >>> 16) & 255) / 255, d).map(v => Math.min(255, Math.max(0, Math.round(v))));
}
// štít paneláku (krátká čelní stěna) v barvě podle hashe budovy; null = stěna v barvě budovy
function panelGable(wc, hs, L, Lmax) {
  if (!FAC2 || L > 16 || L > 0.5 * Lmax || ((hs >>> 26) & 3) === 0) return null;
  const a = hex3(PACC[(hs >>> 21) % PACC.length]);
  return fadeC(mixc(wc, a, 0.7), 0.08, 0).map(v => Math.min(255, Math.max(0, Math.round(v))));
}
let ROOFCU = false;   // poslední střecha z roofCol je měděná (bez textury střechy)
function roofCol(R, i, fc, sloped, hs) {
  const rok = R.rok[i], vy = R.vyuziti[i];
  let c;
  ROOFCU = false;
  if (sloped) {
    if ((vy === 5 || vy === 9 || vy === 15) && rok && rok < 1919 && (hs & 15) === 0) { c = hex3(RP.copper); ROOFCU = true; }
    else if (fc === 3) c = hex3(RP.ind[hs % RP.ind.length]);
    else if ((rok && rok < 1949) || (!rok && R.podlazi[i] >= 3)) c = hex3(RP.tile[hs % RP.tile.length]);
    else c = hex3(RP.house[hs % RP.house.length]);
  } else c = hex3((fc === 3 ? RP.ind : RP.flat)[hs % (fc === 3 ? RP.ind.length : RP.flat.length)]);
  const k = (sloped ? 0.9 : 0.8) + (sloped ? 0.16 : 0.32) * ((hs >>> 12) & 255) / 255;   // ploché střechy a plech: větší rozptyl jasu (vyblednutí, špína)
  return mixc([c[0] * k, c[1] * k, c[2] * k], SAND, 0.06 + 0.2 * ((hs >>> 20) & 255) / 255).map(v => Math.min(255, Math.round(v)));
}
const WSP = [3.2, 3.0, 4.2, 6.0, 3.4], FHD = [3.0, 2.8, 3.0, 4.5, 3.6];

// střecha = minimum rovin h = k0 + kx*x + kz*z (sedlová, valbová, stanová, pultová konvexně; plochá = jedna rovina)
function convexish(r) {   // poměr plochy k obálce (konvexní obal) >= 0,97
  const n = r.length / 2; if (n < 3 || n > 18) return false;
  const pts = []; for (let k = 0; k < n; k++) pts.push([r[2 * k], r[2 * k + 1]]);
  pts.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]), lo = [], up = [];
  for (const p of pts) { while (lo.length >= 2 && cr(lo[lo.length - 2], lo[lo.length - 1], p) <= 0) lo.pop(); lo.push(p); }
  for (let k = pts.length - 1; k >= 0; k--) { const p = pts[k]; while (up.length >= 2 && cr(up[up.length - 2], up[up.length - 1], p) <= 0) up.pop(); up.push(p); }
  const h = lo.slice(0, -1).concat(up.slice(0, -1)); let ha = 0; for (let k = 0; k < h.length; k++) { const a = h[k], b = h[(k + 1) % h.length]; ha += a[0] * b[1] - b[0] * a[1]; }
  return Math.abs(ringArea(r)) >= 0.97 * Math.abs(ha / 2);
}
// střecha pro rodinné a menší bytové domy bez údajů o střeše (RÚIAN typ 0 = plochá/neuvedeno): u jednoduchého půdorysu (4-6 vrcholů, do 400 m², okap do 12 m,
// obdélník ≥ 85 % plochy OBB, kratší strana ≥ 4,5 m) sedlová (75 %) nebo valbová (25 %) podle hashe budovy, sklon ~32°, hřeben po delší straně.
// Jinak null = zůstane plochá s atikou. Jen z dat budovy (žádná náhoda).
let SYNTH = true;   // syntetické střechy domů jen mimo low (q z zprávy; low beze změny geometrie)
function synthRoof(R, i, F, E, rings) {
  if (!SYNTH || rings.length !== 1) return null;
  const r = rings[0], n = r.length / 2, ar = Math.abs(ringArea(r)), pod = R.podlazi[i];
  if (n < 4 || n > 6 || E - F > 12 || E - F < 2.2 || ar > 400 || ar < 20 || pod > 3 || bclass(R, i) !== 2) return null;
  let best = null;
  for (let k = 0; k < n; k++) {
    const k2 = (k + 1) % n, dx = r[2 * k2] - r[2 * k], dz = r[2 * k2 + 1] - r[2 * k + 1], L = Math.hypot(dx, dz); if (L < 0.3) continue;
    const ux = dx / L, uz = dz / L; let u0 = 1e9, u1 = -1e9, v0 = 1e9, v1 = -1e9;
    for (let j = 0; j < n; j++) { const u = r[2 * j] * ux + r[2 * j + 1] * uz, v = -r[2 * j] * uz + r[2 * j + 1] * ux; if (u < u0) u0 = u; if (u > u1) u1 = u; if (v < v0) v0 = v; if (v > v1) v1 = v; }
    const a = (u1 - u0) * (v1 - v0); if (!best || a < best.a) best = { a, ux, uz, u0, u1, v0, v1 };
  }
  if (!best || ar < 0.85 * best.a) return null;
  let eu = best.u1 - best.u0, ev = best.v1 - best.v0, ax = best.ux, az = best.uz;
  const cu = (best.u0 + best.u1) / 2, cv = (best.v0 + best.v1) / 2, cx = cu * best.ux - cv * best.uz, cz = cu * best.uz + cv * best.ux;
  if (ev > eu) { const t = ax; ax = -az; az = t; const te = eu; eu = ev; ev = te; }   // osa A = delší strana (hřeben)
  if (ev < 4.5) return null;
  const bx = -az, bz = ax, hv = ev / 2, tn = 0.62, Rr = E + Math.min(4.2, tn * hv), t = (Rr - E) / hv;
  const pl = (ux, uz, s, c0) => ({ k0: Rr - s * (ux * cx + uz * cz + c0), kx: s * ux, kz: s * uz });
  const P = [pl(bx, bz, -t, 0), pl(bx, bz, t, 0)];
  if ((hh(R.kod[i], 55, 9) & 3) === 0) { const rl = Math.max(0.5, eu - ev); P.push(pl(ax, az, -t, rl / 2), pl(ax, az, t, -rl / 2)); }
  return { planes: P, sloped: true, ax, az, bx, bz, syn: true };
}
function roofPlanes(R, i, F, E, Rr, cx, cz, rings) {
  const type = R.roof[i], th = R.azim[i] / 256 * 2 * Math.PI, ax = Math.cos(th), az = Math.sin(th), bx = -az, bz = ax;
  const rb = R.rect_b[i] * 0.1, rl = R.ridge_len[i] * 0.1, off = R.ridge_off[i] * 0.1;
  const pl = (base, ux, uz, s, c0) => ({ k0: base - s * (ux * cx + uz * cz + c0), kx: s * ux, kz: s * uz });
  if (type === 5 && Rr - E >= 1.2) {
    // složitá střecha: u (skoro) konvexního půdorysu bez dvorů valba ze všech hran (sklon 40°, nahoře plochá v hřebeni) = přímá kostra;
    // jinak plochá v 40 % převýšení a barvou šikmé střechy (z výšky čitelné jako tašky)
    if (rings && rings.length === 1 && ringArea(rings[0]) > 0 && convexish(rings[0])) {
      const r = rings[0], n = r.length / 2, t = 0.84, P = [{ k0: Rr, kx: 0, kz: 0 }];
      for (let k = 0; k < n; k++) {
        const k2 = (k + 1) % n, x0 = r[2 * k], z0 = r[2 * k + 1], dx = r[2 * k2] - x0, dz = r[2 * k2 + 1] - z0, L = Math.hypot(dx, dz); if (L < 0.3) continue;
        const inx = -dz / L, inz = dx / L; P.push({ k0: E - t * (x0 * inx + z0 * inz), kx: t * inx, kz: t * inz });
      }
      return { planes: P, sloped: true, ax, az, bx, bz };
    }
    return { planes: [{ k0: E + 0.4 * (Rr - E), kx: 0, kz: 0 }], sloped: true, ax, az, bx, bz };
  }
  if (type === 0) { const sr = synthRoof(R, i, F, E, rings); if (sr) return sr; }
  if (type === 0 || type === 5 || Rr - E < 0.3 || (type === 1 && Rr - E > 4.5)) return { planes: [{ k0: E, kx: 0, kz: 0 }], sloped: false, ax, az, bx, bz };
  if (type === 1) {
    const tS = Math.min(3, Math.tan(R.slope[i] * Math.PI / 180));
    return { planes: [pl((E + Rr) / 2, ax, az, tS, 0), { k0: Rr, kx: 0, kz: 0 }], sloped: true, ax, az, bx, bz };
  }
  if (rb < 0.8) return { planes: [{ k0: E, kx: 0, kz: 0 }], sloped: false, ax, az, bx, bz };
  const t = Math.min(3, (Rr - E) / rb), P = [pl(Rr, bx, bz, -t, off), pl(Rr, bx, bz, t, off)];
  if (type === 3 || type === 4) { P.push(pl(Rr, ax, az, -t, rl / 2), pl(Rr, ax, az, t, -rl / 2)); }
  return { planes: P, sloped: true, ax, az, bx, bz };
}
function minH(P, x, z) { let m = 1e9; for (const p of P) { const v = p.k0 + p.kx * x + p.kz * z; if (v < m) m = v; } return m; }

// jedna budova do geometrie g; full = fasády, atika, technika
let LASTINFO = null;   // poslední bldGeom (plná LOD): parametry fasády pro 3D detaily (bldMods)
let LASTSYN = false;   // poslední bldGeom použila syntetickou (sedlovou/valbovou) střechu bez údajů v datech
function bldGeom(g, full, rings, R, i, F, E, Rr, tile, ipr) {
  LASTIPR = false;
  BHIST = FAC2 && !!tile && histAt(R.cx[i] * 0.1 + tile.tx * T, R.cz[i] * 0.1 + tile.tz * T);
  if (ipr && full) {   // chyba v datech IPR = vrátit geometrii a postavit dnešní střechu
    const mk = g.mark();
    try { if (bldGeomIpr(g, rings, R, i, F, ipr)) { LASTIPR = true; return; } } catch (e) { IPRST.bad++; }
    g.undo(mk);
  }
  const cx = R.cx[i] * 0.1, cz = R.cz[i] * 0.1;
  const rp = roofPlanes(R, i, F, E, Rr, cx, cz, rings);
  let P = rp.planes;
  // sanita: střecha nad patou na všech vrcholech, jinak plochá v okapu
  for (const r of rings) for (let k = 0; k < r.length; k += 2) if (minH(P, r[k], r[k + 1]) < F + 1.2) { P = [{ k0: E, kx: 0, kz: 0 }]; rp.sloped = false; break; }
  LASTSYN = !!rp.syn && rp.sloped;
  const hs = hh(R.kod[i], 77, 13), fc = bclass(R, i), flat = P.length === 1 && !P[0].kx && !P[0].kz;
  const pod = R.podlazi[i], nfl = pod > 0 ? pod : Math.max(1, Math.round((E - F) / FHD[fc])), fhe = Math.max(2.2, (E - F) / nfl);
  let bv = hh(R.kod[i], 91, 17) & 7; if (fc === 2 && (bv & 3) === 0 && nfl < 3) bv |= 1;   // výlohy v přízemí (fFacade: třída 2, bv&3 = 0) jen u domů od 3 pater
  const wc = wallCol(R, i, fc, hs), rc = roofCol(R, i, fc, rp.sloped, hs >>> 3), orn = ornOf(R, i, fc);
  let Lmax = 0; if (fc === 1) for (const r of rings) for (let k = 0, n = r.length / 2; k < n; k++) { const k2 = (k + 1) % n; Lmax = Math.max(Lmax, Math.hypot(r[2 * k2] - r[2 * k], r[2 * k2 + 1] - r[2 * k + 1])); }
  // materiál střechy (jen plná LOD): 5 taška, 6 lepenka, 7 plech; textura ve shaderu podle třídy ≥ 5 (měděné bez textury)
  const rma = !full || ROOFCU ? 0 : (((rp.sloped ? (fc === 3 ? 7 : 5) : (fc === 3 && (hs & 1) ? 7 : 6)) << 5) | (bv << 2));
  const atika = !full || !flat || rp.sloped ? 0 : E - F > 4.5 && fc !== 3 ? (fc === 1 ? 0.9 : 0.7) : (fc === 3 ? 0.5 : (R.area[i] >= 40 ? 0.3 : 0));
  const wsp = WSP[fc], base = F - 1.2;
  LASTINFO = full ? { P, fc, flat, atika, nfl, fhe, wsp, wc, bv, hs, sloped: rp.sloped, orn } : null;
  // stěny (každá hrana do výšky střechy, zlomy v místech, kde se mění rovina = štíty)
  for (let ri = 0; ri < rings.length; ri++) {
    const r = rings[ri], n = r.length / 2;
    for (let k = 0; k < n; k++) {
      const k2 = (k + 1) % n, x0 = r[2 * k], z0 = r[2 * k + 1], x1 = r[2 * k2], z1 = r[2 * k2 + 1], dx = x1 - x0, dz = z1 - z0, L = Math.hypot(dx, dz);
      if (L < 0.05) continue;
      const nx = dz / L, nz = -dx / L, ts = [0, 1];
      if (P.length > 1) for (let a = 0; a < P.length; a++) for (let b = a + 1; b < P.length; b++) {
        const d0 = (P[a].k0 - P[b].k0) + (P[a].kx - P[b].kx) * x0 + (P[a].kz - P[b].kz) * z0, d1 = (P[a].k0 - P[b].k0) + (P[a].kx - P[b].kx) * x1 + (P[a].kz - P[b].kz) * z1;
        if (d0 * d1 < 0) ts.push(d0 / (d0 - d1));
      }
      ts.sort((a, b) => a - b);
      const ncell = Math.max(1, Math.round(L / wsp)), sd = sdOf(hs, k, ri, fc, orn), ma = full && L >= (fc === 3 ? 3.5 : 2.5) ? (fc << 5) | (bv << 2) | sd : 0;   // krátké stěny bez oken; počet os = round(L/šířka osy), buňky začínají na rohu a na patě (patra = nfl)   // ma: třída 3 b | varianta budovy 3 b | varianta stěny 2 b
      const ec = fc === 1 ? panelGable(wc, hs, L, Lmax) || wc : wc;   // štít paneláku barevně
      let pa = -1, pb = -1;
      for (let q = 0; q < ts.length; q++) {
        const t = ts[q]; if (q > 0 && t - ts[q - 1] < 1e-4) continue;
        const x = x0 + dx * t, z = z0 + dz * t, top = minH(P, x, z) + atika, ct = flat ? top : E;
        const a = g.v(x, base, z, nx, 0, nz, ec, ma, t * ncell, (base - F) / fhe, ct, F), b = g.v(x, top, z, nx, 0, nz, ec, ma, t * ncell, (top - F) / fhe, ct, F);
        if (pa >= 0) { g.t(pa, b, a); g.t(pa, pb, b); }
        pa = a; pb = b;
      }
      if (atika > 0) {   // vnitřní líc atiky (obrácená normála, stejná rovina jako stěna)
        const y0 = E, y1 = E + atika, ic = mixc(wc, [90, 86, 80], 0.25);
        const a = g.v(x0, y0, z0, -nx, 0, -nz, ic, 0, 0, 0, 0, y0 - 100), b = g.v(x1, y0, z1, -nx, 0, -nz, ic, 0, 0, 0, 0, y0 - 100);
        const c = g.v(x1, y1, z1, -nx, 0, -nz, ic, 0, 0, 0, 0, y0 - 100), d = g.v(x0, y1, z0, -nx, 0, -nz, ic, 0, 0, 0, 0, y0 - 100);
        g.t(a, b, c); g.t(a, c, d);
        // krycí deska atiky (římsa): světlá vodorovná plocha přesahuje líc o 12 cm a čelo 8 cm
        const yc = y1 + 0.08, cc = mixc(wc, [226, 224, 216], 0.4), ox = nx * 0.12, oz = nz * 0.12, ix = -nx * 0.28, iz = -nz * 0.28;
        const q0 = g.v(x0 + ox, yc, z0 + oz, 0, 1, 0, cc, 0, 0, 0, 0, y0 - 100), q1 = g.v(x1 + ox, yc, z1 + oz, 0, 1, 0, cc, 0, 0, 0, 0, y0 - 100);
        const q2 = g.v(x1 + ix, yc, z1 + iz, 0, 1, 0, cc, 0, 0, 0, 0, y0 - 100), q3 = g.v(x0 + ix, yc, z0 + iz, 0, 1, 0, cc, 0, 0, 0, 0, y0 - 100);
        g.t(q0, q1, q2); g.t(q0, q2, q3);
        const s0 = g.v(x0 + ox, y1, z0 + oz, nx, 0, nz, cc, 0, 0, 0, 0, y0 - 100), s1 = g.v(x1 + ox, y1, z1 + oz, nx, 0, nz, cc, 0, 0, 0, 0, y0 - 100);
        const s2 = g.v(x1 + ox, yc, z1 + oz, nx, 0, nz, cc, 0, 0, 0, 0, y0 - 100), s3 = g.v(x0 + ox, yc, z0 + oz, nx, 0, nz, cc, 0, 0, 0, 0, y0 - 100);
        g.t(s0, s1, s2); g.t(s0, s2, s3);
      }
    }
  }
  // střecha: každá rovina na své oblasti (ořez půdorysu polorovinami), díry zachované
  const outerIdx = []; for (let ri = 0; ri < rings.length; ri++) if (ringArea(rings[ri]) > 0 || ri === 0) outerIdx.push(ri);
  for (let pk = 0; pk < P.length; pk++) {
    const p = P[pk], l = Math.hypot(p.kx, 1, p.kz), nx = -p.kx / l, ny = 1 / l, nz = -p.kz / l;
    for (let oi = 0; oi < outerIdx.length; oi++) {
      const r0 = outerIdx[oi], r1 = oi + 1 < outerIdx.length ? outerIdx[oi + 1] : rings.length;
      const parts = [];
      for (let ri = r0; ri < r1; ri++) {
        let r = rings[ri];
        for (let qk = 0; qk < P.length && r.length >= 6; qk++) if (qk !== pk) r = clipHP(r, p.k0 - P[qk].k0, p.kx - P[qk].kx, p.kz - P[qk].kz);
        r = dedupe(r);
        if (r.length >= 6 && Math.abs(ringArea(r)) > 0.05) parts.push(r); else if (ri === r0) { parts.length = 0; break; }
      }
      if (!parts.length) continue;
      triangulate(parts[0], parts.slice(1), (ax, az, bx, bz, qx, qz) => {
        const a = g.v(ax, p.k0 + p.kx * ax + p.kz * az, az, nx, ny, nz, rc, rma, 0, 0, 0, -1e4);
        const b = g.v(bx, p.k0 + p.kx * bx + p.kz * bz, bz, nx, ny, nz, rc, rma, 0, 0, 0, -1e4);
        const c = g.v(qx, p.k0 + p.kx * qx + p.kz * qz, qz, nx, ny, nz, rc, rma, 0, 0, 0, -1e4);
        g.t(a, b, c);
      });
    }
  }
  if (full && !NOPROPS) roofProps(g, rings, R, i, P, rp, fc, flat, E, hs, wc, rc);
}
// ---------- střechy z 3D modelu budov IPR Praha (v13.14, data/buildings/ipr, PIR1; data base © IPR Praha, 3D model budov) ----------
// Jen plná LOD na mid/high (hlavní vlákno posílá URL dlaždice jen mimo low). Stěny zůstávají z půdorysu RÚIAN (barva wallCol, okna fFacade do okapu
// z PIR1, štíty nad okapem hladké), vršek každé hrany sleduje profil z PIR1, střecha a detaily (komíny, vikýře, nástavby) jsou trojúhelníky IPR.
// Bez roofProps a atiky (IPR má vlastní detaily). Čistě vizuální: B.rec se nemění. Barvy jen z hashe kódu budovy a roviny (žádná náhoda).
const IPRC = new Map();   // URL → Promise dekódované dlaždice (null = chybí / chyba), nejvýš 12 dlaždic
function iprLoad(url) {
  if (!url || !G.PPIprRoofsDecode) return Promise.resolve(null);
  let p = IPRC.get(url);
  if (!p) {
    p = fetch(url).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer(); }).then(b => G.PPIprRoofsDecode.decodeTile(b)).catch(() => { IPRC.delete(url); return null; });   // chybu si nepamatovat, příště zkusit znovu
    IPRC.set(url, p); if (IPRC.size > 12) IPRC.delete(IPRC.keys().next().value);
  }
  return p;
}
const IPRP = {   // paleta střech historického centra (sRGB): pálené tašky, tmavá břidlice a plech, měděná patina
  tile: [0xb04a2a, 0x9a3f24, 0xbc5a32, 0xa8502e, 0xb4603a, 0x9c4628, 0xc06638, 0xa45434, 0x8e4228],
  dark: [0x4e5052, 0x5a5c5e, 0x46484a, 0x605c58],
  tin: [0x6a6e70, 0x7a7c7a, 0x5e6468],
  copper: [0x6f9a86, 0x5f8f7a, 0x7aa592]
};
const IPRST = { b: 0, tris: 0, bad: 0 };   // počty budov se střechou IPR, trojúhelníků IPR a odmítnutých (profil nesedí, chyba v datech)
let LASTIPR = false;   // poslední bldGeom postavila střechu IPR (B.ipB)
const IPRVM = new Map();   // sdílení vrcholů IPR v rámci budovy: index vrcholu × třída → [normála, index]
function bldGeomIpr(g, rings, R, i, F, ip) {
  const t = ip.t, j = ip.j, e0 = t.eOff[j], ne = t.eOff[j + 1] - e0;
  let nE = 0; for (const r of rings) nE += r.length / 2;
  if (nE !== ne) { IPRST.bad++; return false; }
  const kod = R.kod[i], hs = hh(kod, 77, 13), fc = bclass(R, i);
  const Ei = Math.max(F + 2.2, t.eave[j]);
  const pod = R.podlazi[i], nfl = pod > 0 ? pod : Math.max(1, Math.round((Ei - F) / FHD[fc])), fhe = Math.max(2.2, (Ei - F) / nfl);
  let bv = hh(kod, 91, 17) & 7; if (fc === 2 && (bv & 3) === 0 && nfl < 3) bv |= 1;
  const wc = wallCol(R, i, fc, hs), wsp = WSP[fc], base = F - 1.2, orn = ornOf(R, i, fc);
  // stěny: každá hrana od paty pod terénem po profil vršku z PIR1 (body t 0..1 na hraně, štíty a zlomy), okna do okapu Ei
  const etop = [];
  let ei = e0;
  for (let ri = 0; ri < rings.length; ri++) {
    const r = rings[ri], n = r.length / 2, et = new Float32Array(n);
    etop.push(et);
    for (let k = 0; k < n; k++, ei++) {
      const k2 = (k + 1) % n, x0 = r[2 * k], z0 = r[2 * k + 1], x1 = r[2 * k2], z1 = r[2 * k2 + 1], dx = x1 - x0, dz = z1 - z0, L = Math.hypot(dx, dz);
      et[k] = Ei;
      if (L < 0.05) continue;
      const nx = dz / L, nz = -dx / L, c = t.pc[ei], po = t.pOff[ei];
      const ncell = Math.max(1, Math.round(L / wsp)), sd = sdOf(hs, k, ri, fc, orn), ma = L >= (fc === 3 ? 3.5 : 2.5) ? (fc << 5) | (bv << 2) | sd : 0;
      let pa = -1, pb = -1, mn = 1e9, tl = -1;
      const cnt = c >= 2 ? c : 2;
      for (let q = 0; q < cnt; q++) {
        const tt = c >= 2 ? t.pt[po + q] : q, hv = c >= 2 ? t.ph[po + q] : Ei;
        if (tt - tl < 1e-4 && q > 0) continue; tl = tt;
        const x = x0 + dx * tt, z = z0 + dz * tt, top = Math.max(F + 1, hv); if (top < mn) mn = top;
        const a = g.v(x, base, z, nx, 0, nz, wc, ma, tt * ncell, (base - F) / fhe, Ei, F), b = g.v(x, top, z, nx, 0, nz, wc, ma, tt * ncell, (top - F) / fhe, Ei, F);
        if (pa >= 0) { g.t(pa, b, a); g.t(pa, pb, b); }
        pa = a; pb = b;
      }
      et[k] = Math.min(mn, Ei);
    }
  }
  // střecha: barva budovy podle hashe (převážně tašky, menšina břidlice/plech, vzácně měď u velkých nebo strmých střech)
  const t0 = t.tOff[j], t1 = t.tOff[j + 1], v0 = t.vOff[j], P = t.pos, I = t.idx, ox = ip.ox, oz = ip.oz;
  let smax = 0, area = 0;
  for (let q = t0; q < t1; q++) {
    if (t.cls[q] !== 0) continue;
    const a = 3 * (v0 + I[3 * q]), b = 3 * (v0 + I[3 * q + 1]), c = 3 * (v0 + I[3 * q + 2]);
    const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], wx = P[c] - P[a], wy = P[c + 1] - P[a + 1], wz = P[c + 2] - P[a + 2];
    const nx = uy * wz - uz * wy, ny = uz * wx - ux * wz, nz = ux * wy - uy * wx, l = Math.hypot(nx, ny, nz); if (l < 1e-9) continue;
    area += Math.abs(ny) / 2; const s = Math.hypot(nx, nz) / Math.abs(ny || 1e-6); if (s > smax) smax = s;
  }
  const rh = hh(kod, 203, 29), rsel = (rh & 255) / 255;
  let rcs, rmat;
  if ((area > 350 || smax > 1.5) && ((rh >>> 8) & 15) === 0) { rcs = IPRP.copper[(rh >>> 12) % 3]; rmat = 7; }
  else if (rsel < 0.74) { rcs = IPRP.tile[(rh >>> 12) % IPRP.tile.length]; rmat = 5; }
  else if (rsel < 0.9) { rcs = IPRP.dark[(rh >>> 12) % IPRP.dark.length]; rmat = 5; }
  else { rcs = IPRP.tin[(rh >>> 12) % IPRP.tin.length]; rmat = 7; }
  const rc0 = hex3(rcs), fl0 = hex3(RP.flat[hs % RP.flat.length]), kb = 0.92 + 0.14 * ((rh >>> 16) & 255) / 255, sb = 0.6 + 0.8 * ((rh >>> 24) & 255) / 255;
  const dcs = mixc(wc, [120, 112, 104], 0.18), dtop = mixc(rc0, [60, 58, 56], 0.35);
  const VM = IPRVM; VM.clear();
  const cl255 = v => Math.min(255, Math.max(0, Math.round(v)));
  for (let q = t0; q < t1; q++) {
    const cls = t.cls[q], ia = [I[3 * q], I[3 * q + 1], I[3 * q + 2]];
    const a = 3 * (v0 + ia[0]), b = 3 * (v0 + ia[1]), c = 3 * (v0 + ia[2]);
    const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], wx = P[c] - P[a], wy = P[c + 1] - P[a + 1], wz = P[c + 2] - P[a + 2];
    let nx = uy * wz - uz * wy, ny = uz * wx - ux * wz, nz = ux * wy - uy * wx; const l = Math.hypot(nx, ny, nz); if (l < 1e-9) continue;
    nx /= l; ny /= l; nz /= l;
    if (cls !== 2 && ny < 0) { nx = -nx; ny = -ny; nz = -nz; }
    // barva roviny: jemná odchylka tónu podle roviny (hash normály), navátý písek na méně strmých plochách
    const ph = hh(Math.round(nx * 50), Math.round(nz * 50), kod & 0xffff), pk = 0.95 + 0.08 * ((ph & 255) / 255);
    let col, ma;
    if (cls === 0) {
      const sand = (0.04 + 0.2 * Math.min(1, Math.max(0, (ny - 0.6) / 0.35))) * sb;
      col = mixc(rc0.map(v => v * kb * pk), SAND, sand); ma = (rmat << 5) | (bv << 2);
    } else if (cls === 1) {
      col = mixc(fl0.map(v => v * (0.85 + 0.25 * ((rh >>> 20) & 255) / 255)), SAND, 0.1 + 0.2 * ((hs >>> 20) & 255) / 255); ma = (6 << 5) | (bv << 2);
    } else if (cls === 2) { col = dcs.map(v => v * pk); ma = 0; }
    else { col = mixc(dtop, SAND, 0.12 * ny); ma = ny > 0.97 ? 0 : (rmat << 5) | (bv << 2); }
    col = col.map(cl255);
    const vi = [0, 0, 0];
    for (let m = 0; m < 3; m++) {
      const key = ia[m] * 4 + cls; let arr = VM.get(key), hit = -1;
      if (arr) for (let h = 0; h < arr.length; h += 4) if (arr[h] * nx + arr[h + 1] * ny + arr[h + 2] * nz > 0.9995) { hit = arr[h + 3]; break; }
      if (hit < 0) {
        const o = 3 * (v0 + ia[m]);
        hit = g.v(P[o] + ox, P[o + 1], P[o + 2] + oz, nx, ny, nz, col, ma, 0, 0, 0, -1e4);
        if (!arr) VM.set(key, arr = []); arr.push(nx, ny, nz, hit);
      }
      vi[m] = hit;
    }
    g.t(vi[0], vi[1], vi[2]);
  }
  IPRST.b++; IPRST.tris += t1 - t0;
  LASTSYN = false;
  LASTINFO = { P: [{ k0: Ei, kx: 0, kz: 0 }], fc, flat: true, atika: 0, nfl, fhe, wsp, wc, bv, hs, sloped: false, etop, E: Ei, ipr: true, orn };
  return true;
}
function box(g, x, y, z, sx, sy, sz, ax, az, col) {   // kvádr bez dna, osa A = (ax, az), y = spodek
  const bx = -az, bz = ax, hx = sx / 2, hz = sz / 2;
  const C = (u, w, yy) => [x + ax * u + bx * w, yy, z + az * u + bz * w];
  const F = (p0, p1, p2, p3, nx, ny, nz) => {
    const a = g.v(p0[0], p0[1], p0[2], nx, ny, nz, col, 0, 0, 0, 0, -1e4), b = g.v(p1[0], p1[1], p1[2], nx, ny, nz, col, 0, 0, 0, 0, -1e4);
    const c = g.v(p2[0], p2[1], p2[2], nx, ny, nz, col, 0, 0, 0, 0, -1e4), d = g.v(p3[0], p3[1], p3[2], nx, ny, nz, col, 0, 0, 0, 0, -1e4);
    g.t(a, c, b); g.t(a, d, c);
  };
  const y1 = y + sy;
  F(C(-hx, -hz, y1), C(hx, -hz, y1), C(hx, hz, y1), C(-hx, hz, y1), 0, 1, 0);
  F(C(-hx, -hz, y), C(hx, -hz, y), C(hx, -hz, y1), C(-hx, -hz, y1), -bx, 0, -bz);
  F(C(hx, hz, y), C(-hx, hz, y), C(-hx, hz, y1), C(hx, hz, y1), bx, 0, bz);
  F(C(hx, -hz, y), C(hx, hz, y), C(hx, hz, y1), C(hx, -hz, y1), ax, 0, az);
  F(C(-hx, hz, y), C(-hx, -hz, y), C(-hx, -hz, y1), C(-hx, hz, y1), -ax, 0, -az);
}
// střešní technika a komíny (jen plná LOD), jen z hashe budovy; počty přidaných prvků podle třídy do ROOFCNT (bitva je hlásí do __roofStats.props)
let NOPROPS = false;
const ROOFCNT = { hala: 0, panelak: 0, obcan: 0, dum: 0, vikyr: 0 };
function quad(g, p0, p1, p2, p3, nx, ny, nz, col) {   // čtyřúhelník bez fasády (materiál budov je oboustranný)
  const a = g.v(p0[0], p0[1], p0[2], nx, ny, nz, col, 0, 0, 0, 0, -1e4), b = g.v(p1[0], p1[1], p1[2], nx, ny, nz, col, 0, 0, 0, 0, -1e4);
  const c = g.v(p2[0], p2[1], p2[2], nx, ny, nz, col, 0, 0, 0, 0, -1e4), d = g.v(p3[0], p3[1], p3[2], nx, ny, nz, col, 0, 0, 0, 0, -1e4);
  g.t(a, b, c); g.t(a, c, d);
}
// vikýř na šikmé rovině střechy: čelo s oknem kolmo ke spádu v bodě q (výška střechy y0), boky a plochá stříška zapuštěné do střechy proti spádu
function dormer(g, q, y0, dx, dz, s, wc, rc) {
  const w = 1.5, hF = 1.25, len = hF / s + 0.3, ex = -dz, ez = dx, yt = y0 + hF, yb = y0 - 0.05;
  const P = (u, v, y) => [q[0] + ex * u - dx * v, y, q[1] + ez * u - dz * v];   // u napříč, v proti spádu (dovnitř střechy)
  const gl = [44, 54, 62], fr = mixc(wc, [235, 232, 224], 0.35), w2 = w / 2;
  // čelo: rám kolem okna 0,8 × 0,7 m
  quad(g, P(-w2, 0, yb), P(w2, 0, yb), P(w2, 0, y0 + 0.3), P(-w2, 0, y0 + 0.3), dx, 0, dz, fr);
  quad(g, P(-w2, 0, y0 + 1.0), P(w2, 0, y0 + 1.0), P(w2, 0, yt), P(-w2, 0, yt), dx, 0, dz, fr);
  quad(g, P(-w2, 0, y0 + 0.3), P(-0.4, 0, y0 + 0.3), P(-0.4, 0, y0 + 1.0), P(-w2, 0, y0 + 1.0), dx, 0, dz, fr);
  quad(g, P(0.4, 0, y0 + 0.3), P(w2, 0, y0 + 0.3), P(w2, 0, y0 + 1.0), P(0.4, 0, y0 + 1.0), dx, 0, dz, fr);
  quad(g, P(-0.4, -0.0, y0 + 0.3), P(0.4, 0, y0 + 0.3), P(0.4, 0, y0 + 1.0), P(-0.4, 0, y0 + 1.0), dx, 0, dz, gl);
  for (const sg of [-1, 1]) quad(g, P(sg * w2, 0, yb), P(sg * w2, len, yb), P(sg * w2, len, yt), P(sg * w2, 0, yt), sg * ex, 0, sg * ez, wc);
  const rc2 = rc.map(v => Math.round(v * 0.85));
  quad(g, P(-w2 - 0.08, -0.12, yt), P(w2 + 0.08, -0.12, yt), P(w2 + 0.08, len, yt), P(-w2 - 0.08, len, yt), 0, 1, 0, rc2);
  quad(g, P(-w2 - 0.08, -0.12, yt - 0.1), P(w2 + 0.08, -0.12, yt - 0.1), P(w2 + 0.08, -0.12, yt), P(-w2 - 0.08, -0.12, yt), dx, 0, dz, rc2);
}
function roofProps(g, rings, R, i, P, rp, fc, flat, E, hs, wc, rc) {
  const area = R.area[i], cx = R.cx[i] * 0.1, cz = R.cz[i] * 0.1, ra = R.rect_a[i] * 0.1, rb = R.rect_b[i] * 0.1, ax = rp.ax, az = rp.az, bx = rp.bx, bz = rp.bz;
  const at = (u, w) => [cx + ax * u + bx * w, cz + az * u + bz * w];
  const inside = (q, m) => pip(rings, q[0], q[1]) && pip(rings, q[0] + m, q[1]) && pip(rings, q[0] - m, q[1]) && pip(rings, q[0], q[1] + m) && pip(rings, q[0], q[1] - m);
  const r = k => h01(hs, k, 5);
  const cn = c => { ROOFCNT[c]++; return true; };
  const chim = [];
  if (flat && area >= 60) {
    const placed = [];
    const free = (q, s) => { for (const p of placed) if (Math.abs(q[0] - p[0]) < s + p[2] && Math.abs(q[1] - p[1]) < s + p[2]) return false; placed.push([q[0], q[1], s]); return true; };
    if (fc === 1) {   // panelák: strojovny výtahů a šachty
      const nsh = Math.min(6, 2 + Math.floor(area / 300));
      for (let k = 0; k < nsh; k++) { const q = at((k % 2 ? 1 : -1) * ra * (0.2 + 0.6 * r(k)), ((k >> 1) % 2 ? 1 : -1) * rb * (0.15 + 0.4 * r(k + 9))); if (inside(q, 1.4) && free(q, 1.8) && cn('panelak')) box(g, q[0], E, q[1], 2.6, 2.4, 2.2, ax, az, [205, 200, 186]); }
      for (let k = 0; k < 4; k++) { const q = at((r(k + 20) - 0.5) * ra * 1.6, (r(k + 30) - 0.5) * rb * 1.2); if (inside(q, 0.5) && free(q, 0.6) && cn('panelak')) box(g, q[0], E, q[1], 0.6, 1.3, 0.6, ax, az, [168, 164, 154]); }
    } else if (fc === 3) {   // hala: světlíky a VZT
      const ns = Math.min(5, Math.round(area / 500));
      for (let k = 0; k < ns; k++) { const q = at((r(k) - 0.5) * ra, (k / Math.max(1, ns - 1) - 0.5) * rb * 1.2); if (inside(q, 1.2) && free(q, 1.2) && cn('hala')) box(g, q[0], E, q[1], Math.min(ra * 0.9, 14), 0.6, 1.6, ax, az, [150, 172, 182]); }
      const nv = Math.min(5, 1 + Math.floor(area / 600)), VC = [[185, 188, 190], [205, 203, 194], [150, 158, 162], [176, 150, 130]];
      for (let k = 0; k < nv; k++) { const q = at((r(k + 40) - 0.5) * ra * 1.5, (r(k + 50) - 0.5) * rb * 1.5); if (inside(q, 1.8) && free(q, 2) && cn('hala')) { box(g, q[0], E, q[1], 3, 1.6, 2, ax, az, VC[(hs >>> (3 * k)) & 3]); box(g, q[0], E + 1.6, q[1], 2.4, 0.12, 1.5, ax, az, [70, 74, 76]); } }
      // odvětrávací komínky, chladiče a schodišťová nástavba (podle velikosti haly)
      const nvt = Math.min(8, Math.floor(area / 250));
      for (let k = 0; k < nvt; k++) { const q = at((r(k + 90) - 0.5) * ra * 1.7, (r(k + 100) - 0.5) * rb * 1.7); if (inside(q, 0.8) && free(q, 0.8) && cn('hala')) { box(g, q[0], E, q[1], 0.5, 1.1, 0.5, ax, az, [160, 164, 166]); box(g, q[0], E + 1.1, q[1], 0.75, 0.1, 0.75, ax, az, [62, 66, 68]); } }
      if (area >= 400) for (let k = 0; k < 2; k++) { const q = at((r(k + 110) - 0.5) * ra * 1.4, (r(k + 120) - 0.5) * rb * 1.4); if (inside(q, 1.5) && free(q, 1.6) && cn('hala')) box(g, q[0], E, q[1], 2.6, 0.9, 1.3, ax, az, [190, 192, 190]); }
      if (area >= 800) { const q = at(ra * 0.7 * (r(130) < 0.5 ? -1 : 1), rb * 0.55 * (r(131) < 0.5 ? -1 : 1)); if (inside(q, 1.8) && free(q, 2) && cn('hala')) box(g, q[0], E, q[1], 2.8, 2.6, 2.4, ax, az, [196, 190, 176]); }
    } else if (area >= 150 && (hs & 3)) {   // bytové a občanské: VZT jednotky, strojovna
      const nv = 1 + ((hs >>> 4) & 1) + (area > 600 ? 1 : 0);
      for (let k = 0; k < nv; k++) { const q = at((r(k + 60) - 0.5) * ra * 1.3, (r(k + 70) - 0.5) * rb * 1.2); if (inside(q, 1.6) && free(q, 1.8) && cn('obcan')) box(g, q[0], E, q[1], 2.4, 1.5, 2.0, ax, az, k ? [180, 184, 187] : [210, 205, 191]); }
    }
  } else if (!flat && (fc === 2 || fc === 4) && rb > 2 && ((hs >>> 6) & 3) !== 0) {   // komín na šikmé střeše
    const nk = 1 + (area > 160 && (hs & 64) ? 1 : 0);
    for (let k = 0; k < nk; k++) {
      const q = at((r(k + 80) - 0.5) * ra * 1.1, (k ? -1 : 1) * rb * 0.3);
      if (!inside(q, 0.7)) continue;
      cn('dum'); chim.push(q);
      const y = minH(P, q[0], q[1]);
      box(g, q[0], y - 0.6, q[1], 0.6, 1.8, 0.7, ax, az, [138, 106, 88]);
      box(g, q[0], y + 1.2, q[1], 0.85, 0.15, 0.95, ax, az, [74, 68, 64]);
    }
  }
  // vikýře (v13.7): domy a činžáky se šikmou střechou, 1–3 na hlavní roviny střechy; čelo musí ležet celé na jedné rovině a stříška se zanořit do střechy
  if (!flat && rp.sloped && fc === 2 && P.length >= 2 && area >= 70 && rb > 3 && ((hs >>> 10) & 3) !== 0) {
    const nd = Math.min(3, 1 + Math.floor(area / 160));
    for (let k = 0; k < nd * 2; k++) {
      const sg = k & 1 ? 1 : -1, u = ((k >> 1) - (nd - 1) / 2) * Math.min(4.5, ra * 1.6 / nd) + (r(k + 140) - 0.5) * 0.6;
      const q = at(u, sg * rb * 0.42);
      if (!inside(q, 1.3)) continue;
      const y0 = minH(P, q[0], q[1]); let pk = -1;
      for (let a = 0; a < P.length; a++) if (Math.abs(P[a].k0 + P[a].kx * q[0] + P[a].kz * q[1] - y0) < 1e-3) { pk = a; break; }
      if (pk < 0) continue;
      const p = P[pk], s = Math.hypot(p.kx, p.kz); if (s < 0.35 || s > 2.2) continue;
      const dx = -p.kx / s, dz = -p.kz / s, ex = -dz, ez = dx, len = 1.25 / s + 0.3;
      const on = (x, z) => Math.abs(minH(P, x, z) - (p.k0 + p.kx * x + p.kz * z)) < 1e-3;
      if (!on(q[0] + ex * 0.85, q[1] + ez * 0.85) || !on(q[0] - ex * 0.85, q[1] - ez * 0.85)) continue;
      const bx2 = q[0] - dx * len, bz2 = q[1] - dz * len;
      if (minH(P, bx2, bz2) < y0 + 1.3 || minH(P, bx2 + ex * 0.85, bz2 + ez * 0.85) < y0 + 1.3 || minH(P, bx2 - ex * 0.85, bz2 - ez * 0.85) < y0 + 1.3) continue;
      if (chim.some(c => Math.hypot(c[0] - q[0], c[1] - q[1]) < 2.2)) continue;
      chim.push(q); ROOFCNT.vikyr++;
      dormer(g, q, y0, dx, dz, s, wc, rc);
    }
  }
}

// ---------- 3D detaily fasád (v13.7): moduly pro instancování v bitvě (40-budovy: bdet*) ----------
// Každý modul = záznam MODS (Float32, MODST hodnot): druh (0 kvádr, 1 rám okna plný, 2 rám zjednodušený), maska LOD (1 plná, 2 zjednodušená), index budovy,
// kotva x,y,z (bitva; střed v ose stěny a výšce, na líci stěny), vnější normála nx,nz, rozměr W,H,D (kvádr: šířka, výška, hloubka od líce; rám: otvor W × H), barva lineárně.
// Okna sedí na buňkách fFacade: osa i = [i, i+1] × L/ncell od vrcholu k, patro j = F + [j, j+1] × fhe; obdélník okna podle třídy jako ve shaderu.
// Dveře a vrata se volí stejným celočíselným hashem jako ve shaderu (fhi = fHi). Jen z dat budovy (žádná náhoda).
const MODST = 14;
function fhi(i, j, s) {
  let h = (Math.imul(i, 0x9E3779B1) + Math.imul(j, 0x85EBCA6B) + Math.imul(s, 0xC2B2AE35)) >>> 0;
  h ^= h >>> 15; h = Math.imul(h, 0x2C1B3C6D) >>> 0; h ^= h >>> 12; h = Math.imul(h, 0x297A2D39) >>> 0; h ^= h >>> 15;
  return (h >>> 8) / 16777216;
}
const ACCP = [[214, 120, 84], [92, 140, 170], [196, 170, 96], [128, 160, 110], [170, 110, 120], [226, 220, 205]];
function bldMods(M, b, near) {
  const I = b.info, fc = I.fc; if (!fc) return;
  const { P, flat, atika, nfl, fhe, wsp, bv, hs, orn } = I, F = b.F, E = b.E, rings = b.rings, ox = b.dx, oz = b.dz, bi = b.idx;
  const L3 = c => [lin(c[0]), lin(c[1]), lin(c[2])];
  const wc = I.wc, cW = L3(wc), cLt = L3(mixc(wc, [240, 238, 232], 0.4)), cDk = L3(mixc(wc, [60, 56, 52], 0.55)), cCor = L3(mixc(wc, [236, 232, 222], 0.3));
  const cDoor = L3([58, 50, 44]), cShop = L3([46, 48, 50]), cCan = L3(mixc(wc, [150, 150, 146], 0.5)), cAcc = L3(mixc(wc, ACCP[(hs >>> 5) % ACCP.length], 0.55));
  const ct = flat ? E + atika : E, shop = fc === 2 && (bv & 3) === 0;
  const add = (kind, mask, x, y, z, nx, nz, W, H, D, c) => { M.push(kind, mask, bi, x + ox, y, z + oz, nx, nz, W, H, D, c[0], c[1], c[2]); };
  // nejdelší stěna vnějšího prstence: vchody paneláku
  let kL = -1, lL = 0; { const r = rings[0], n = r.length / 2; for (let k = 0; k < n; k++) { const k2 = (k + 1) % n, l = Math.hypot(r[2 * k2] - r[2 * k], r[2 * k2 + 1] - r[2 * k + 1]); if (l > lL) { lL = l; kL = k; } } }
  for (let ri = 0; ri < rings.length; ri++) {
    const r = rings[ri], n = r.length / 2;
    for (let k = 0; k < n; k++) {
      const k2 = (k + 1) % n, x0 = r[2 * k], z0 = r[2 * k + 1], x1 = r[2 * k2], z1 = r[2 * k2 + 1], dx = x1 - x0, dz = z1 - z0, L = Math.hypot(dx, dz);
      if (L < (fc === 3 ? 3.5 : 2.5)) continue;   // stejně jako ma v bldGeom: krátké stěny bez oken
      const tx = dx / L, tz = dz / L; let nx = tz, nz = -tx;
      const mx = (x0 + x1) / 2, mz = (z0 + z1) / 2;
      if (pip(rings, mx + nx * 0.3, mz + nz * 0.3)) { nx = -nx; nz = -nz; }
      const ncell = Math.max(1, Math.round(L / wsp)), cw = L / ncell, sdi = sdOf(hs, k, ri, fc, orn), s5 = (bv << 2) | sdi;
      // výška stěny (střecha nad stěnou: u štítu nejnižší v rozích), moduly jen pod ní
      const wt = I.etop ? I.etop[ri][k] : Math.min(minH(P, x0, z0), minH(P, x1, z1), minH(P, mx, mz)) + (flat ? atika : 0), ymax = Math.min(wt, ct);   // střecha IPR: nejnižší bod profilu hrany
      // vnitřní (konkávní) rohy: hluboké prvky (balkony, stříšky) nesmí zasahovat do sousední stěny
      const concA = pip(rings, x0 + (nx - tx) * 0.3, z0 + (nz - tz) * 0.3), concB = pip(rings, x1 + (nx + tx) * 0.3, z1 + (nz + tz) * 0.3);
      // zakrytí sousední budovou (společná zeď, blízký soused): výška střechy souseda před osou (0,5 a 1,4 m od líce)
      const occ = new Float32Array(ncell).fill(-1e9);
      for (let i = 0; i < ncell; i++) {
        const t = (i + 0.5) / ncell, px = x0 + dx * t + ox, pz = z0 + dz * t + oz;
        for (const o of [0.5, 1.4]) { const h = near(bi, px + nx * o, pz + nz * o); if (h > occ[i]) occ[i] = h; }
      }
      const at = (t, o) => [x0 + dx * t + nx * o, z0 + dz * t + nz * o];
      const ok = (i, yb) => occ[i] < yb + 0.05;
      const deepOk = (i, D) => (!concA || i * cw >= D + 0.15) && (!concB || (ncell - 1 - i) * cw >= D + 0.15);
      // pás přes celou stěnu (římsy, parapetní pásy): po úsecích os bez zakrytí
      const band = (yc, H, D, c, mask) => {
        if (yc + H / 2 > ymax + 0.01) return;
        let i0 = -1;
        for (let i = 0; i <= ncell; i++) {
          const free = i < ncell && ok(i, yc - H / 2);
          if (free && i0 < 0) i0 = i;
          if (!free && i0 >= 0) {
            let t0 = i0 / ncell, t1 = i / ncell;
            if (i0 === 0 && !concA) t0 -= D / L; if (i === ncell && !concB) t1 += D / L;   // vnější rohy: přesah o hloubku, ať se pásy potkají
            if (i0 === 0 && concA) t0 += D / L; if (i === ncell && concB) t1 -= D / L;
            if (t1 > t0) { const q = at((t0 + t1) / 2, 0); add(0, mask, q[0], yc, q[1], nx, nz, (t1 - t0) * L, H, D, c); }
            i0 = -1;
          }
        }
      };
      const fy = j => F + j * fhe;
      const win = (i, j, rx0, ry0, rx1, ry1, c, simple) => {   // rám okna na buňce (i, j), obdélník v podílech buňky
        const yb = fy(j) + ry0 * fhe, yt = fy(j) + ry1 * fhe;
        if (yt + 0.14 > ymax || !ok(i, yb - 0.1)) return;
        const q = at((i + (rx0 + rx1) / 2) / ncell, 0);
        add(1, 1, q[0], (yb + yt) / 2, q[1], nx, nz, (rx1 - rx0) * cw, yt - yb, 0, c);
        if (simple) add(2, 2, q[0], (yb + yt) / 2, q[1], nx, nz, (rx1 - rx0) * cw, yt - yb, 0, c);
      };
      const boxC = (i, tc, yc, W, H, D, o, c, mask) => { const q = at(tc, o); add(0, mask, q[0], yc, q[1], nx, nz, W, H, D, c); };
      if (fc === 1) {   // panelák: rámy oken, lodžie s parapetním panelem a příčkami (sloupec podle fFacade: lg), vchody se stříškou na nejdelší stěně
        const lgo = sdi >= 2 ? 1 : 0, ent = new Set();
        if (ri === 0 && k === kL && L >= 12) { const ns = Math.max(1, Math.round(L / 16)); for (let e = 0; e < ns; e++) ent.add(Math.min(ncell - 1, Math.floor((e + 0.5) * ncell / ns))); }
        for (let j = 0; j < nfl; j++) for (let i = 0; i < ncell; i++) {
          if (fy(j + 1) > ymax + 0.01) continue;
          const tc = (i + 0.5) / ncell;
          if (j === 0 && ent.has(i)) {
            if (!ok(i, F)) continue;
            const dh = 0.84 * fhe + 0.12, Wd = 0.6 * cw + 0.3;
            boxC(i, tc, F + dh / 2, Wd, dh, 0.12, 0, cDoor, 3);
            if (deepOk(i, 1.4)) boxC(i, tc, F + dh + 0.14, Math.min(cw * 0.95 + 0.6, 3.6), 0.2, 1.4, 0, cCan, 3);
            continue;
          }
          const lg = ((i + lgo) & 1) === 0 && j >= 1;
          win(i, j, 0.2, 0.36, 0.8, 0.84, cLt, true);
          if (lg && ok(i, fy(j) - 0.2) && deepOk(i, 1.05)) {
            const W = cw * 0.9;
            boxC(i, tc, fy(j) - 0.08, W, 0.16, 1.05, 0, cW, 1);
            boxC(i, tc, fy(j) + 0.5, W, 1.0, 0.08, 0.97, cAcc, 1);
            if (fy(j + 1) - 0.16 > fy(j) + 0.2) for (const sg of [-1, 1]) boxC(i, tc + sg * (W / 2 - 0.05) / L, fy(j) + (fhe - 0.16) / 2, 0.1, fhe - 0.16, 1.05, 0, cW, 1);
            boxC(i, tc, fy(j) + 0.42, W, 1.16, 1.05, 0, cAcc, 2);
          }
        }
      } else if (fc === 2) {   // dům/činžák: šambrány oken, portál dveří, výlohy, kordonová římsa nad přízemím, mezipatrové římsy u starých domů, korunní římsa
        for (let j = 0; j < nfl; j++) for (let i = 0; i < ncell; i++) {
          if (fy(j + 1) > ymax + 0.01) continue;
          if (j === 0 && shop) { win(i, 0, 0.05, 0.10, 0.95, 0.78, cShop, false); continue; }
          if (j === 0 && fhi(i, 0, s5) < 0.22) { win(i, 0, 0.38, 0.0, 0.62, 0.72, cLt, false); continue; }
          win(i, j, 0.36, 0.34, 0.64, 0.78, cLt, true);
        }
        if (nfl >= 2) band(fy(1) + 0.02, 0.22, 0.18, cCor, 3);
        if (FAC2 ? orn && (bv & 6) !== 6 : b.rok && b.rok < 1919) for (let j = 2; j < nfl; j++) band(fy(j) + 0.02, 0.12, 0.1, cCor, 1);   // mezipatrové římsy = fFacade (zdobný dům, bv ≠ 6, 7)
        const ch = nfl >= 2 ? 0.45 : 0.25, cd = nfl >= 2 ? 0.4 : 0.2;
        band(ymax - ch / 2 - 0.02, ch, cd, cCor, 3);
      } else if (fc === 3) {   // hala: světlíkový pás pod okapem (parapet a nadpraží), vrata s rámem
        if (sdi >= 2 && ct - F > 3.2) { band(ct - 2.0 - 0.07, 0.14, 0.22, cCor, 3); band(ct - 0.8 + 0.05, 0.1, 0.14, cCor, 3); }
        for (let i = 0; i < ncell; i++) {
          if (fhi(i, 0, s5 + 32) >= 0.12 || fy(0.8) + 0.3 > ymax) continue;
          win(i, 0, 0.2, 0.0, 0.8, 0.8, cDk, false);
          if (ok(i, F)) boxC(i, (i + 0.5) / ncell, F + 0.8 * fhe + 0.12, 0.6 * cw + 0.3, 0.22, 0.25, 0, cDk, 2);
        }
      } else {   // občanská/kancelář: výlohy v přízemí s římsou nad nimi, pásová okna (parapetní pásy), u části budov svislé lizény, korunní římsa
        for (let i = 0; i < ncell; i++) win(i, 0, 0.05, 0.10, 0.95, 0.78, cShop, false);
        band(fy(1) - 0.02, 0.22, 0.32, cCor, 3);
        for (let j = 1; j < nfl; j++) { band(fy(j) + 0.30 * fhe - 0.07, 0.14, 0.15, cCor, 3); band(fy(j) + 0.76 * fhe + 0.05, 0.1, 0.1, cCor, 1); }
        if ((bv & 1) && nfl >= 2) for (let i = 1; i < ncell; i++) {
          const y0 = fy(1), y1 = ymax - 0.12; if (y1 - y0 < 2 || !ok(i - 1, y0) || !ok(i, y0)) continue;
          boxC(i, i / ncell, (y0 + y1) / 2, 0.3, y1 - y0, 0.2, 0, cCor, 3);
        }
        if (nfl >= 2) band(ymax - 0.17, 0.3, 0.26, cCor, 3);
      }
    }
  }
}
// kódy RÚIAN budov nahrazených modely dominant (35-svet-dominanty): op 'cfg' jednou po vytvoření workeru; geometrie se nestaví, rastr střech zůstává
let SKIP = new Set();
async function opBld(m) {
  SYNTH = m.q !== 'low'; NOPROPS = false; FAC2 = !m.nofac2;
  const buf = await (await fetch(m.url)).arrayBuffer();
  const t = await G.PPBuildingsDecode.decodeTile(buf);
  const R = t.rec, n = t.n, ox = t.tx * T, oz = t.tz * T, tr = [];
  // lokální vrcholy a obálky (pro výběr na hlavním vlákně)
  const nvv = t.verts.length / 2, xy = new Float32Array(nvv * 2);
  for (let v = 0; v < nvv; v++) { xy[2 * v] = t.verts[2 * v] - ox; xy[2 * v + 1] = t.verts[2 * v + 1] - oz; }
  const bb = new Float32Array(n * 6);
  const sum = new Float32Array(OVR * OVR * 4), DRB = 256;
  const g1 = m.lev >= 1 ? new Geo(false) : null, g2 = m.lev >= 2 ? new Geo(true) : null;
  let tris = 0, skip = null;
  const it = g2 && m.q !== 'low' ? await iprLoad(m.ipr) : null; for (const k in IPRST) IPRST[k] = 0;   // střechy IPR jen v plné LOD
  for (let i = 0; i < n; i++) {
    const rs = t.ringsOf(i), F = 150 + R.foot[i] * 0.1, E = F + R.eave[i] * 0.1, Rr = F + R.ridge[i] * 0.1;
    const rings = [];
    let x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9;
    for (const q of rs) {
      const r = new Array(q.count * 2);
      for (let k = 0; k < q.count; k++) { const x = xy[2 * (q.start + k)], z = xy[2 * (q.start + k) + 1]; r[2 * k] = x; r[2 * k + 1] = z; if (x < x0) x0 = x; if (x > x1) x1 = x; if (z < z0) z0 = z; if (z > z1) z1 = z; }
      rings.push(r);
    }
    bb[6 * i] = x0; bb[6 * i + 1] = z0; bb[6 * i + 2] = x1; bb[6 * i + 3] = z1; bb[6 * i + 4] = F - 1.2; bb[6 * i + 5] = Rr + 2.5;
    // rastr střech (přehled): barva střechy × pokrytí
    const hs = hh(R.kod[i], 77, 13), fc = bclass(R, i), sl = (R.roof[i] >= 1 && R.roof[i] <= 4) || (R.roof[i] === 5 && R.ridge[i] - R.eave[i] >= 12);
    const rc = roofCol(R, i, fc, sl, hs >>> 3), lr = lin(rc[0]), lg = lin(rc[1]), lb = lin(rc[2]), bs = DRB / OVR;
    scanFill(rings, DRB, (row, a, b) => { for (let x = a; x <= b; x++) { const o = 4 * (((row / bs) | 0) * OVR + ((x / bs) | 0)); sum[o] += lr; sum[o + 1] += lg; sum[o + 2] += lb; sum[o + 3] += 1; } });
    if (SKIP.size && SKIP.has(R.kod[i])) { (skip || (skip = new Uint8Array(n)))[i] = 1; continue; }   // dominanta: kreslí ji model
    if (g2) { const j = it ? it.find(R.kod[i]) : -1; bldGeom(g2, true, rings, R, i, F, E, Rr, t, j >= 0 ? { t: it, j, ox: it.ox - ox, oz: it.oz - oz } : null); }
    if (g1) {
      if (R.area[i] < 12 && !g2) continue;
      const rr = [];
      for (let k = 0; k < rings.length; k++) { const r = dp(rings[k], 0.9), a = ringArea(r); if (k > 0 && a < 0 && -a < 40) continue; rr.push(r); }
      bldGeom(g1, false, rr, R, i, F, E, Rr, t);
    }
  }
  const ov = new Uint8Array(OVR * OVR * 4), inv = 1 / ((DRB / OVR) ** 2);
  for (let p = 0; p < OVR * OVR; p++) { const c = sum[4 * p + 3]; if (!c) continue; const k = Math.min(1, c * inv); ov[4 * p] = Math.round(sum[4 * p] / c * k * 255); ov[4 * p + 1] = Math.round(sum[4 * p + 1] / c * k * 255); ov[4 * p + 2] = Math.round(sum[4 * p + 2] / c * k * 255); ov[4 * p + 3] = Math.round(k * 255); }
  const rec = {};
  for (const k in R) { rec[k] = R[k]; tr.push(R[k].buffer); }
  const tel = new Array(n); for (let i = 0; i < n; i++) tel[i] = t.tel(i);
  const ringLen = t.ringLen.slice(), ringEnd = t.ringEnd.slice();
  tr.push(xy.buffer, bb.buffer, ov.buffer, ringLen.buffer, ringEnd.buffer);
  if (skip) tr.push(skip.buffer);
  const G1 = g1 && g1.out(tr), G2 = g2 && g2.out(tr);
  if (G1) tris += G1.idx.length / 3; if (G2) tris += G2.idx.length / 3;
  return [{ n, rec, tel, xy, bb, ov, ringLen, ringEnd, g1: G1, g2: G2, tris, skip, ipr: it ? Object.assign({}, IPRST) : null }, tr];
}

// ---------- OSM: plochy, silnice, tratě, voda, mosty, budovy navíc ----------
// styl pásu (aR.w): třída silnice 1..21, tratě 30 + cls, potoky 50 + cls; + 64*min(pruhy,7) + 1024*povrch + 16384*jednosměrka
const RW = { 1: 11, 2: 9, 3: 8, 4: 7.5, 5: 6.5, 6: 5.5, 7: 5, 8: 4.5, 9: 3.5, 10: 5, 11: 2.8, 12: 2, 13: 1.4, 14: 2.2, 15: 2, 16: 1.5, 17: 6, 20: 45, 21: 18 };
const RAILW = { 1: 3.4, 2: 2.6, 3: 3.0, 4: 3.4, 5: 2.4, 6: 3.0, 7: 3 };
const WWW = { 2: 2.4, 3: 6, 4: 1.2, 5: 1.0 };
function featRings(L, f, off) {   // kruhy prvku f (od vrcholu off) jako pole [x,z,...]
  const out = []; let v = off.v;
  for (let k = 0; k < L.ringCounts[f]; k++) {
    const nv = L.ringVerts[off.r++], r = new Array(nv * 2);
    for (let j = 0; j < nv; j++) { r[2 * j] = L.x[v + j]; r[2 * j + 1] = L.z[v + j]; }
    v += nv; out.push(r);
  }
  off.v = v; return out;
}
function eachFeat(L, cb) { if (!L) return; const off = { v: 0, r: 0 }; for (let f = 0; f < L.nfeat; f++) cb(f, featRings(L, f, off)); }
// pás podél lomené čáry: zhuštěný po d m, výška hy(x, z, s) (s = vzdálenost podél), normála nf(x,z) nebo null (nahoru)
function ribbon(g, pts, hw, code, hy, nf, dseg) {
  const n = pts.length / 2; if (n < 2) return 0;
  const sx = [], sz = [], ox = [], oz = [], S = [];
  let s = 0;
  for (let i = 0; i < n; i++) {
    const px = pts[2 * i], pz = pts[2 * i + 1];
    let nx = 0, nz = 0;
    if (i > 0) { const dx = px - pts[2 * i - 2], dz = pz - pts[2 * i - 1], L = Math.hypot(dx, dz) || 1; nx += -dz / L; nz += dx / L; }
    if (i < n - 1) { const dx = pts[2 * i + 2] - px, dz = pts[2 * i + 3] - pz, L = Math.hypot(dx, dz) || 1; nx += -dz / L; nz += dx / L; }
    const l = Math.hypot(nx, nz) || 1; nx /= l; nz /= l;
    let k = 1;
    if (i > 0 && i < n - 1) { const dx = px - pts[2 * i - 2], dz = pz - pts[2 * i - 1], L = Math.hypot(dx, dz) || 1, c = nx * (-dz / L) + nz * (dx / L); k = 1 / Math.max(0.5, c); }
    if (i > 0) s += Math.hypot(px - pts[2 * i - 2], pz - pts[2 * i - 1]);
    sx.push(px); sz.push(pz); ox.push(nx * hw * k); oz.push(nz * hw * k); S.push(s);
  }
  const nn = [0, 1, 0];
  let pl = -1, pr = -1, cnt = 0;
  for (let i = 0; i < n - 1; i++) {
    const L = S[i + 1] - S[i], m = Math.max(1, Math.ceil(L / dseg));
    for (let q = (i === 0 ? 0 : 1); q <= m; q++) {
      const t = q / m, x = sx[i] + (sx[i + 1] - sx[i]) * t, z = sz[i] + (sz[i + 1] - sz[i]) * t, ofx = ox[i] + (ox[i + 1] - ox[i]) * t, ofz = oz[i] + (oz[i + 1] - oz[i]) * t, ss = S[i] + L * t;
      const lx = x + ofx, lz = z + ofz, rx = x - ofx, rz = z - ofz;
      if (nf) nf(lx, lz, nn);
      const a = g.v(lx, hy(lx, lz, ss), lz, nn[0], nn[1], nn[2]); g.ar(-1, ss, hw, code);
      if (nf) nf(rx, rz, nn);
      const b = g.v(rx, hy(rx, rz, ss), rz, nn[0], nn[1], nn[2]); g.ar(1, ss, hw, code);
      if (pl >= 0) { g.t(pl, a, b); g.t(pl, b, pr); cnt += 2; }   // přední strana nahoru (CCW při pohledu shora)
      pl = a; pr = b;
    }
  }
  return cnt;
}
// výšky mostů a ramp z data/bridges/bridges.json (PBR1, pipeline/build/bridges.py, README v data/bridges): osa cesty podle OSM id
// ve světových souřadnicích; bod se promítne na osu a výška se interpoluje. Načte se jednou na worker (cache podle URL).
let BRJP = null, BRJU = '';
function brjLoad(url) {
  if (!url) return Promise.resolve(null);
  if (BRJU !== url) { BRJU = url; BRJP = fetch(url, { cache: 'no-cache' }).then(r => r.ok ? r.json() : null).then(d => d && d.format === 'PBR1' ? brjDec(d) : null).catch(() => null); }
  return BRJP;
}
function brjPts(a) { const P = new Float64Array(a.length); let x = 0, z = 0, y = 0; for (let i = 0; i + 2 < a.length; i += 3) { x += a[i]; z += a[i + 1]; y += a[i + 2]; P[i] = x / 10; P[i + 1] = z / 10; P[i + 2] = y / 10; } return P; }
function brjDec(d) {
  const w = new Map(), r = new Map();
  for (const q of d.ways || []) w.set(q[0], { f: q[1], p: brjPts(q[2]) });
  for (const q of d.ramps || []) { let a = r.get(q[0]); if (!a) r.set(q[0], a = []); a.push(brjPts(q[2])); }
  return { w, r };
}
const PJ = [0, 0, 0];   // průmět: vzdálenost, výška, 1 = za koncem osy
function projP(P, x, z) {
  const n = P.length / 3; let best = 1e18, y = NaN, e = 0;
  if (n === 1) { PJ[0] = Math.hypot(x - P[0], z - P[1]); PJ[1] = P[2]; PJ[2] = 1; return PJ; }
  for (let k = 0; k < n - 1; k++) {
    const ax = P[3 * k], az = P[3 * k + 1], dx = P[3 * k + 3] - ax, dz = P[3 * k + 4] - az, l2 = dx * dx + dz * dz;
    let t = l2 > 0 ? ((x - ax) * dx + (z - az) * dz) / l2 : 0, b = 0;
    if (t < 0) { t = 0; b = k === 0 ? 1 : 0; } else if (t > 1) { t = 1; b = k === n - 2 ? 1 : 0; }
    const d = Math.hypot(x - ax - dx * t, z - az - dz * t);
    if (d < best) { best = d; y = P[3 * k + 2] + (P[3 * k + 5] - P[3 * k + 2]) * t; e = b; }
  }
  PJ[0] = best; PJ[1] = y; PJ[2] = e; return PJ;
}
// boky nájezdové rampy (opěrné zdi až do terénu), kde je rampa nad terénem
function rampWalls(g, pts, hw, hy, H0) {
  const n = pts.length / 2;
  for (let i = 0; i < n - 1; i++) {
    const x0 = pts[2 * i], z0 = pts[2 * i + 1], x1 = pts[2 * i + 2], z1 = pts[2 * i + 3], L = Math.hypot(x1 - x0, z1 - z0); if (L < 0.05) continue;
    const nx = -(z1 - z0) / L, nz = (x1 - x0) / L, m = Math.max(1, Math.ceil(L / 6));
    for (let q = 0; q < m; q++) {
      const ta = q / m, tb = (q + 1) / m, ax = x0 + (x1 - x0) * ta, az = z0 + (z1 - z0) * ta, bx = x0 + (x1 - x0) * tb, bz = z0 + (z1 - z0) * tb;
      for (const sg of [1, -1]) {
        const xa = ax + nx * hw * sg, za = az + nz * hw * sg, xb = bx + nx * hw * sg, zb = bz + nz * hw * sg;
        const ya = hy(xa, za), yb = hy(xb, zb), ga = H0(xa, za), gb = H0(xb, zb);
        if (ya - ga < 0.25 && yb - gb < 0.25) continue;
        quadV(g, xa, za, xb, zb, Math.min(ga, ya) - 0.5, Math.min(gb, yb) - 0.5, ya, yb, nx * sg, nz * sg, 60);
      }
    }
  }
}
// mosty: navazující úseky (stejné koncové body) do řetězců, výška lineárně mezi konci řetězce (konce na terénu; konec na hraně dlaždice se nebere)
function bridgeChains(items) {
  const key = (x, z) => Math.round(x * 20) + ',' + Math.round(z * 20);
  const ends = new Map();
  items.forEach((it, k) => { const p = it.pts, n = p.length / 2; [key(p[0], p[1]), key(p[2 * n - 2], p[2 * n - 1])].forEach(kk => { if (!ends.has(kk)) ends.set(kk, []); ends.get(kk).push(k); }); });
  const comp = new Int32Array(items.length).fill(-1); let nc = 0;
  for (let k = 0; k < items.length; k++) {
    if (comp[k] >= 0) continue;
    const st = [k]; comp[k] = nc;
    while (st.length) {
      const c = st.pop(), p = items[c].pts, n = p.length / 2;
      for (const kk of [key(p[0], p[1]), key(p[2 * n - 2], p[2 * n - 1])]) for (const o of ends.get(kk)) if (comp[o] < 0) { comp[o] = nc; st.push(o); }
    }
    nc++;
  }
  return { comp, nc, ends, key };
}
function onEdge(x, z) { return x < 0.3 || z < 0.3 || x > T - 0.3 || z > T - 0.3; }

async function opOsm(m) {
  const buf = await (await fetch(m.url)).arrayBuffer();
  const t = await G.PPVectorDecode.decodeTile(buf), Ly = t.layers, tr = [];
  const lev = m.lev, hl = lev >= 1 ? await heightFn(m.ter, t.tx, t.tz) : null;
  const brj = lev >= 1 ? await brjLoad(m.brj) : null, ox = t.tx * T, oz = t.tz * T;
  // --- rastr ploch a vody 512² (2,5 m)
  const cls = new Uint8Array(DR * DR), road = new Uint8Array(DR * DR);
  eachFeat(Ly.areas, (f, rings) => { const c = Ly.areas.cols.cls[f]; if (!LU[c]) return; scanFill(rings, DR, (row, a, b) => cls.fill(c, row * DR + a, row * DR + b + 1)); });
  eachFeat(Ly.water, (f, rings) => { if (Ly.water.cols.cls[f] === 7) return; scanFill(rings, DR, (row, a, b) => cls.fill(40, row * DR + a, row * DR + b + 1)); });
  // hlavní silnice a tratě do přehledu (pásy jako polygony)
  const thick = (pts, w, val) => { for (let i = 0; i + 3 < pts.length; i += 2) { const x0 = pts[i], z0 = pts[i + 1], x1 = pts[i + 2], z1 = pts[i + 3], L = Math.hypot(x1 - x0, z1 - z0) || 1, nx = -(z1 - z0) / L * w / 2, nz = (x1 - x0) / L * w / 2; scanFill([[x0 + nx, z0 + nz, x1 + nx, z1 + nz, x1 - nx, z1 - nz, x0 - nx, z0 - nz]], DR, (row, a, b) => road.fill(val, row * DR + a, row * DR + b + 1)); } };
  eachFeat(Ly.roads, (f, rings) => { const c = Ly.roads.cols.cls[f]; if (c > 5 || Ly.roads.cols.tunnel[f] === 1) return; thick(rings[0], Math.max(c <= 3 ? 16 : 11, (Ly.roads.cols.w[f] || 0) * 0.1 || RW[c]), 41); });   // v přehledu (20 m/px) širší, ať jsou hlavní tahy čitelné z výšky
  eachFeat(Ly.rails, (f, rings) => { const c = Ly.rails.cols.cls[f]; if (c === 4 || Ly.rails.cols.tunnel[f] || Ly.rails.cols.svc[f]) return; thick(rings[0], 9, 42); });
  const ov = downRGBA(cls, DR, road, new Uint8Array(OVR * OVR * 4)); tr.push(ov.buffer);
  const res = { ov, lev };
  if (lev >= 1) { res.det = clsToRGBA(cls, DR); tr.push(res.det.buffer); }
  if (lev < 1) return [res, tr];
  const nrm = (x, z, o) => normalAt(hl, x, z, o), nn = [0, 1, 0];
  const dseg = m.ter && m.ter.l3 && m.ter.l3.some(Boolean) ? 4 : 8;
  const gr = new Geo(null, true), gb = new Geo(null, true);
  const H0 = (x, z) => hl(x, z);
  // potoky a kanály (pod silnicemi)
  eachFeat(Ly.waterways, (f, rings) => {
    const C = Ly.waterways.cols, c = C.cls[f]; if (c === 1 || c >= 6 || C.tunnel[f]) return;
    if (lev < 2 && c >= 4) return;
    const w = C.w[f] ? Math.min(30, C.w[f] * 0.1) : WWW[c] || 2;
    ribbon(gr, rings[0], w / 2, 50 + c, (x, z) => H0(x, z) + 0.05, nrm, dseg);
  });
  // silnice a tratě (mosty zvlášť), pořadí z dat: méně důležité dřív, hlavní a mosty navrch
  const bridges = [];
  const addLine = (kind, C, f, pts) => {
    let code, hw;
    if (kind === 'r') {
      const c = C.cls[f]; if (C.tunnel[f] === 1 || C.tunnel[f] === 3) return;
      if (lev < 2 && (c >= 9 && c !== 17 && c !== 20 && c !== 21)) return;
      const w = C.w[f] ? C.w[f] * 0.1 : RW[c] || 4; hw = Math.max(0.6, Math.min(30, w)) / 2;
      code = c + 64 * Math.min(7, C.lanes[f] || 0) + 1024 * (C.surf[f] || 0) + 16384 * (C.oneway[f] ? 1 : 0);
    } else {
      const c = C.cls[f]; if (C.tunnel[f]) return; if (c === 4 && !C.bridge[f]) return;
      if (lev < 2 && C.svc[f]) return;
      hw = (RAILW[c] || 3) / 2 * (C.svc[f] ? 0.85 : 1); code = 30 + c;
    }
    const id = C.id ? C.id[f] : 0;
    if (C.bridge[f]) { bridges.push({ pts, hw, code, layer: C.layer ? C.layer[f] : 0, W: brj && id ? brj.w.get(id) : null }); return; }
    const ra = brj && id ? brj.r.get(id) : null;
    if (!ra) { ribbon(gr, pts, hw, code, (x, z) => H0(x, z) + 0.06, nrm, dseg); return; }
    // nájezdová rampa: výška klesá z mostovky na terén (jen uvnitř úseku rampy), boky jako opěrné zdi
    const ry = (x, z) => { let y = H0(x, z) + 0.06; for (const P of ra) { projP(P, x + ox, z + oz); if (PJ[0] < 4 && !PJ[2] && PJ[1] > y) y = PJ[1]; } return y; };
    ribbon(gr, pts, hw, code, ry, nrm, dseg); rampWalls(gb, pts, hw, ry, H0);
  };
  eachFeat(Ly.roads, (f, rings) => addLine('r', Ly.roads.cols, f, rings[0]));
  eachFeat(Ly.rails, (f, rings) => addLine('t', Ly.rails.cols, f, rings[0]));
  // mosty
  if (bridges.length) {
    const bc = bridgeChains(bridges);
    for (let c = 0; c < bc.nc; c++) {
      const its = bridges.filter((it, k) => bc.comp[k] === c);
      // konce řetězce = body, kde končí jen jeden úsek
      const cnt = new Map(); its.forEach(it => { const p = it.pts, n = p.length / 2; [[p[0], p[1]], [p[2 * n - 2], p[2 * n - 1]]].forEach(q => { const k = bc.key(q[0], q[1]); cnt.set(k, (cnt.get(k) || [0, q])); cnt.get(k)[0]++; }); });
      const E = []; cnt.forEach(v => { if (v[0] === 1) E.push(v[1]); });
      let ends = E.filter(q => !onEdge(q[0], q[1]));
      if (ends.length < 2 && E.length > ends.length) ends = E;   // most přes hranu dlaždice: s jediným koncem by byla mostovka vodorovná (Radotínský, schod 45 m)
      if (!ends.length) ends = [[its[0].pts[0], its[0].pts[1]]];
      // výška konce: z bridges.json, když konec leží na ose úseku se známou výškou (navazuje na něj), jinak terén
      const eh = ends.map(q => { for (const it of its) if (it.W) { projP(it.W.p, q[0] + ox, q[1] + oz); if (PJ[0] < 1) return PJ[1]; } return H0(q[0], q[1]); });
      // výška: vážený průměr konců podle vzdálenosti (u dvou konců = lineárně), nejméně terén + 0,5 m
      const hy = (x, z) => {
        let w = 0, s = 0;
        for (let k = 0; k < ends.length; k++) { const d = Math.hypot(x - ends[k][0], z - ends[k][1]) + 0.01, ww = 1 / d; w += ww; s += ww * eh[k]; }
        return Math.max(s / w + 0.15, H0(x, z) + 0.5);
      };
      for (const it of its) {
        if (!it.W) { bridgeGeom(gb, it, hy, H0); continue; }
        // výška z bridges.json (stejná osa ve všech dlaždicích = bez schodu na hraně); most s modelem dominanty: deska těsně pod mostovkou modelu, bez pilířů
        const P = it.W.p, lo = (it.W.f & 2) ? 0.35 : 0; it.lm = lo > 0;
        bridgeGeom(gb, it, (x, z) => { projP(P, x + ox, z + oz); return PJ[0] < 8 ? Math.max(PJ[1] - lo, H0(x, z) + 0.2) : hy(x, z); }, H0);
      }
    }
  }
  res.roads = gr.out(tr); res.bridges = gb.out(tr);
  // vodní plochy: hladina z terénu uvnitř (25. percentil po pásech 64 m u řek, 30. percentil u ostatních)
  const gw = new Geo(null);
  eachFeat(Ly.water, (f, rings) => {
    const c = Ly.water.cols.cls[f];
    let zmin = 1e9, zmax = -1e9; for (const r of rings) for (let k = 1; k < r.length; k += 2) { zmin = Math.min(zmin, r[k]); zmax = Math.max(zmax, r[k]); }
    const big = c === 1 || c === 4 || c === 8, BZ = 64, nb = big ? Math.max(1, Math.ceil((zmax - zmin) / BZ)) : 1, bands = []; for (let b = 0; b < nb; b++) bands.push([]);
    scanFill(rings, 256, (row, a, b) => { const z = (row + 0.5) * 5; for (let x = a; x <= b; x += 1) bands[Math.min(nb - 1, Math.max(0, Math.floor((z - zmin) / BZ)))].push(hl((x + 0.5) * 5, z)); });
    const lv = bands.map(b => { if (!b.length) return NaN; b.sort((p, q) => p - q); return b[Math.floor(b.length * 0.5)]; });
    let last = NaN; for (let b = 0; b < nb; b++) { if (lv[b] === lv[b]) last = lv[b]; else lv[b] = last; }
    last = NaN; for (let b = nb - 1; b >= 0; b--) { if (lv[b] === lv[b]) last = lv[b]; else lv[b] = last; }
    if (lv[0] !== lv[0]) { let mn = 1e9; for (const r of rings) for (let k = 0; k < r.length; k += 2) mn = Math.min(mn, hl(r[k], r[k + 1])); lv.fill(mn); }
    const level = z => { const fb = (z - zmin) / BZ - 0.5, i0 = Math.max(0, Math.min(nb - 1, Math.floor(fb))), i1 = Math.min(nb - 1, i0 + 1), tt = Math.max(0, Math.min(1, fb - i0)); return lv[i0] + (lv[i1] - lv[i0]) * tt + 0.25; };
    const r0 = dedupe(rings[0]); if (r0.length < 6) return;
    const holes = rings.slice(1).map(dedupe).filter(r => r.length >= 6);
    // směr toku (řeky a kanály): tangenta břehu u každého vrcholu, orientovaná k severu (-z); shader ji čte z xz normály (viz 34-svet-vrstvy)
    const flow = new Map();
    if (c === 1 || c === 4) for (const r of [r0].concat(holes)) {
      const m = r.length / 2;
      for (let k = 0; k < m; k++) {
        const pr = (k + m - 1) % m, nx = (k + 1) % m; let tx = r[2 * nx] - r[2 * pr], tz = r[2 * nx + 1] - r[2 * pr + 1]; const ln = Math.hypot(tx, tz);
        if (ln < 1e-6) continue; tx /= ln; tz /= ln; if (0.25 * tx - tz < 0) { tx = -tx; tz = -tz; }
        flow.set(r[2 * k] + ',' + r[2 * k + 1], [tx * 0.8, tz * 0.8]);
      }
    }
    const fv = (x, z) => flow.get(x + ',' + z) || [0, 0];
    triangulate(r0, holes, (ax, az, bx, bz, qx, qz) => {
      const fa = fv(ax, az), fb = fv(bx, bz), fq = fv(qx, qz);
      const a = gw.v(ax, level(az), az, fa[0], 1, fa[1]), b = gw.v(bx, level(bz), bz, fb[0], 1, fb[1]), d = gw.v(qx, level(qz), qz, fq[0], 1, fq[1]); gw.t(a, b, d);
    });
  });
  res.water = gw.out(tr);
  // OSM budovy navíc (bez RÚIAN): jednoduché bloky
  if (lev >= 2 && Ly.buildings_extra) {
    const L = Ly.buildings_extra, gx = new Geo(false);
    const BH = { garage: 2.6, garages: 2.6, shed: 2.4, roof: 3.5, carport: 2.6, hut: 2.6, greenhouse: 2.6, kiosk: 2.8, service: 3.0, transformer_tower: 4, container: 2.6 };
    eachFeat(L, (f, rings) => {
      const bt = L.cols.btype ? L.strings[L.cols.btype[f] - 1] || 'yes' : 'yes', lv = L.cols.levels ? L.cols.levels[f] : 0, hgt = L.cols.height ? L.cols.height[f] * 0.1 : 0;
      const r0 = dedupe(rings[0]); if (r0.length < 6) return;
      let F = 1e9; for (let k = 0; k < r0.length; k += 2) F = Math.min(F, hl(r0[k], r0[k + 1]));
      const h = hgt > 0 ? hgt : lv > 0 ? lv * 3 + 0.5 : (BH[bt] || 3.2);
      const hs = hh(Math.round(r0[0] * 10), Math.round(r0[1] * 10), 3);
      const wc = mixc(hex3(bt === 'garage' || bt === 'garages' ? 0xd0ccc2 : bt === 'shed' || bt === 'hut' ? 0xa08a6c : bt === 'greenhouse' ? 0xbfd0cc : [0xd8cfbd, 0xc9c2b4, 0xe2d6c0][hs % 3]), SAND, 0.12).map(Math.round);
      const rc = hex3([0x6f6b66, 0x7e7d78, 0x8a857c, 0x6b5a4c][(hs >>> 5) % 4]);
      bldGeomSimple(gx, [r0].concat(rings.slice(1).map(dedupe).filter(r => r.length >= 6)), F, F + h, wc, rc);
    });
    res.xb = gx.out(tr);
  }
  return [res, tr];
}
function bldGeomSimple(g, rings, F, top, wc, rc) {
  const base = F - 0.8;
  for (const r of rings) {
    const n = r.length / 2;
    for (let k = 0; k < n; k++) {
      const k2 = (k + 1) % n, x0 = r[2 * k], z0 = r[2 * k + 1], x1 = r[2 * k2], z1 = r[2 * k2 + 1], L = Math.hypot(x1 - x0, z1 - z0); if (L < 0.05) continue;
      const nx = (z1 - z0) / L, nz = -(x1 - x0) / L;
      const a = g.v(x0, base, z0, nx, 0, nz, wc, 0), b = g.v(x1, base, z1, nx, 0, nz, wc, 0), c = g.v(x1, top, z1, nx, 0, nz, wc, 0), d = g.v(x0, top, z0, nx, 0, nz, wc, 0);
      g.t(a, c, b); g.t(a, d, c);
    }
  }
  triangulate(rings[0], rings.slice(1), (ax, az, bx, bz, qx, qz) => { const a = g.v(ax, top, az, 0, 1, 0, rc, 0), b = g.v(bx, top, bz, 0, 1, 0, rc, 0), c = g.v(qx, top, qz, 0, 1, 0, rc, 0); g.t(a, b, c); });
}
function bridgeGeom(g, it, hy, H0) {
  const pts = it.pts, hw = it.hw, n = pts.length / 2;
  // mostovka (styl jako silnice), boky, spodek, zábradlí; pilíře po ~32 m, kde je pod mostem víc než 4 m
  ribbon(g, pts, hw, it.code, (x, z) => hy(x, z), null, 6);
  const TH = 1.1, RH = 1.0;
  let s = 0, nextP = 16;
  for (let i = 0; i < n - 1; i++) {
    const x0 = pts[2 * i], z0 = pts[2 * i + 1], x1 = pts[2 * i + 2], z1 = pts[2 * i + 3], L = Math.hypot(x1 - x0, z1 - z0); if (L < 0.05) continue;
    const nx = -(z1 - z0) / L, nz = (x1 - x0) / L, m = Math.max(1, Math.ceil(L / 6));
    for (let q = 0; q < m; q++) {
      const ta = q / m, tb = (q + 1) / m, ax = x0 + (x1 - x0) * ta, az = z0 + (z1 - z0) * ta, bx = x0 + (x1 - x0) * tb, bz = z0 + (z1 - z0) * tb;
      const ya = hy(ax, az), yb = hy(bx, bz);
      for (const sg of [1, -1]) {
        const ex = nx * hw * sg, ez = nz * hw * sg;
        // bok (od mostovky dolů o TH) a zábradlí (nahoru o RH, tenké)
        quadV(g, ax + ex, az + ez, bx + ex, bz + ez, ya - TH, yb - TH, ya, yb, nx * sg, nz * sg, 60);
        quadV(g, ax + ex * 0.97, az + ez * 0.97, bx + ex * 0.97, bz + ez * 0.97, ya, yb, ya + RH, yb + RH, nx * sg, nz * sg, 61);
        quadV(g, bx + ex * 0.97, bz + ez * 0.97, ax + ex * 0.97, az + ez * 0.97, yb, ya, yb + RH, ya + RH, -nx * sg, -nz * sg, 61);
      }
      // spodek
      const a = g.v(ax + nx * hw, ya - TH, az + nz * hw, 0, -1, 0); g.ar(0, 0, 0, 60);
      const b = g.v(bx + nx * hw, yb - TH, bz + nz * hw, 0, -1, 0); g.ar(0, 0, 0, 60);
      const c = g.v(bx - nx * hw, yb - TH, bz - nz * hw, 0, -1, 0); g.ar(0, 0, 0, 60);
      const d = g.v(ax - nx * hw, ya - TH, az - nz * hw, 0, -1, 0); g.ar(0, 0, 0, 60);
      g.t(a, b, c); g.t(a, c, d); g.t(a, c, b); g.t(a, d, c);
    }
    while (!it.lm && nextP < s + L) {
      const tt = (nextP - s) / L, px = x0 + (x1 - x0) * tt, pz = z0 + (z1 - z0) * tt, y = hy(px, pz), gy = H0(px, pz);
      if (y - TH - gy > 4) { const ux = (x1 - x0) / L, uz = (z1 - z0) / L; pierBox(g, px, pz, ux, uz, 1.6, hw * 2 * 0.92, gy - 1.5, y - TH); }
      nextP += 32;
    }
    s += L;
  }
}
function quadV(g, ax, az, bx, bz, ya0, yb0, ya1, yb1, nx, nz, code) {
  const a = g.v(ax, ya0, az, nx, 0, nz); g.ar(0, 0, 0, code);
  const b = g.v(bx, yb0, bz, nx, 0, nz); g.ar(0, 0, 0, code);
  const c = g.v(bx, yb1, bz, nx, 0, nz); g.ar(0, 0, 0, code);
  const d = g.v(ax, ya1, az, nx, 0, nz); g.ar(0, 0, 0, code);
  // přední strana = směr normály
  const cr = (bx - ax) * nz - (bz - az) * nx;   // y složka (b-a)×(up)·… zjednodušeně: podle pořadí bodů vůči normále
  if (cr > 0) { g.t(a, b, c); g.t(a, c, d); } else { g.t(a, c, b); g.t(a, d, c); }
}
function pierBox(g, x, z, ux, uz, th, w, y0, y1) {
  const vx = -uz, vz = ux, C = (a, b) => [x + ux * a + vx * b, z + uz * a + vz * b];
  const P = [C(-th / 2, -w / 2), C(th / 2, -w / 2), C(th / 2, w / 2), C(-th / 2, w / 2)];
  for (let k = 0; k < 4; k++) {
    const p = P[k], q = P[(k + 1) % 4], L = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1, nx = (q[1] - p[1]) / L, nz = -(q[0] - p[0]) / L;
    quadV(g, p[0], p[1], q[0], q[1], y0, y0, y1, y1, nx, nz, 60);
  }
}

// ---------- stromy ----------
// druhy: 0 listnatý, 1 jehličnatý, 2 ovocný, 3 keř. Instance: p = (x, y, z, výška), c = (sRGB, natočení)
const TCOL = [[0x5c7634, 0x66803a, 0x557030, 0x6c8640, 0x4d672c, 0x687a38], [0x3f5a34, 0x47603a, 0x3a5438, 0x4c6640], [0x6a8638, 0x748f42, 0x7a8a40], [0x667a3a, 0x5a7036, 0x748040]];   // V1: listnaté a jehličnaté tmavší a zelenější než vyschlá tráva
async function opTrees(m) {
  const [ipr, osm, areas] = await Promise.all([m.urls[0], m.urls[1], m.osm].map(u => u ? fetch(u).then(r => r.ok ? r.arrayBuffer() : null).then(b => b && G.PPVectorDecode.decodeTile(b)).catch(() => null) : null));
  const tx = m.tx, tz = m.tz, hl = await heightFn(m.ter, tx, tz);
  const K = [[], [], [], []];
  const add = (k, x, z, h, seed) => {
    if (x < 0 || z < 0 || x >= T || z >= T) return;
    const pal = TCOL[k], c = hex3(pal[seed % pal.length]), b = 0.88 + 0.22 * ((seed >>> 8) & 255) / 255;
    K[k].push(x, hl(x, z) - 0.25, z, h, Math.min(255, c[0] * b) | 0, Math.min(255, c[1] * b) | 0, Math.min(255, c[2] * b) | 0, (seed >>> 16) & 255);
  };
  let nIpr = 0, nOsm = 0, nFill = 0;
  if (ipr && ipr.layers.trees) {
    const L = ipr.layers.trees;
    for (let i = 0; i < L.nfeat; i++) {
      const kind = L.cols.kind[i], leaf = L.cols.leaf[i], x = L.x[i], z = L.z[i], s = hh(L.qx[i], L.qz[i], 11);
      if (kind === 4) continue;
      let k = kind === 2 || kind === 3 || leaf === 5 ? 3 : leaf === 1 ? 1 : leaf === 3 ? 2 : leaf === 4 ? ((s & 3) === 0 ? 1 : 0) : ((s & 7) === 0 ? 1 : 0);
      const r = ((s >>> 4) & 1023) / 1023;
      const h = k === 3 ? (kind === 3 ? 1 + r : 1.3 + 1.6 * r) : k === 1 ? 9 + 11 * r : k === 2 ? 4 + 3 * r : (L.cols.row[i] ? 7 + 6 * r : 8 + 9 * r);
      add(k, x, z, h, s); nIpr++;
    }
  }
  if (osm) {
    const L = osm.layers.trees;
    if (L) for (let i = 0; i < L.nfeat; i++) {
      const s = hh(L.qx[i], L.qz[i], 13), leaf = L.cols.leaf[i], r = ((s >>> 4) & 1023) / 1023;
      const k = leaf === 2 ? 1 : leaf === 3 ? ((s & 1) ? 1 : 0) : 0, h = L.cols.h && L.cols.h[i] ? Math.min(35, L.cols.h[i]) : (k ? 10 + 9 * r : 8 + 8 * r);
      add(k, L.x[i], L.z[i], h, s); nOsm++;
    }
    const R2 = osm.layers.tree_rows;
    if (R2) eachFeat(R2, (f, rings) => {
      const p = rings[0], leaf = R2.cols.leaf[f]; let carry = 4;
      for (let i = 0; i + 3 < p.length; i += 2) {
        const x0 = p[i], z0 = p[i + 1], x1 = p[i + 2], z1 = p[i + 3], L = Math.hypot(x1 - x0, z1 - z0);
        let d = carry;
        while (d < L) { const x = x0 + (x1 - x0) * d / L, z = z0 + (z1 - z0) * d / L, s = hh(Math.round(x * 10), Math.round(z * 10), 17); add(leaf === 2 ? 1 : 0, x, z, 7 + 6 * ((s >>> 4) & 255) / 255, s); nOsm++; d += 8; }
        carry = d - L;
      }
    });
  }
  // výplň lesů a křovin (OSM plochy les/křoviny), mimo silnice a vodu; hustota podle kvality
  if (areas && areas.layers.areas) {
    const Ly = areas.layers, cls = new Uint8Array(DR * DR), blk = new Uint8Array(DR * DR);
    eachFeat(Ly.areas, (f, rings) => { const c = Ly.areas.cols.cls[f]; scanFill(rings, DR, (row, a, b) => cls.fill(c, row * DR + a, row * DR + b + 1)); });
    eachFeat(Ly.water, (f, rings) => scanFill(rings, DR, (row, a, b) => blk.fill(1, row * DR + a, row * DR + b + 1)));
    const thick = (pts, w) => { for (let i = 0; i + 3 < pts.length; i += 2) { const x0 = pts[i], z0 = pts[i + 1], x1 = pts[i + 2], z1 = pts[i + 3], L = Math.hypot(x1 - x0, z1 - z0) || 1, nx = -(z1 - z0) / L * w / 2, nz = (x1 - x0) / L * w / 2; scanFill([[x0 + nx, z0 + nz, x1 + nx, z1 + nz, x1 - nx, z1 - nz, x0 - nx, z0 - nz]], DR, (row, a, b) => blk.fill(1, row * DR + a, row * DR + b + 1)); } };
    eachFeat(Ly.roads, (f, rings) => { const c = Ly.roads.cols.cls[f]; if (Ly.roads.cols.tunnel[f] === 1) return; thick(rings[0], (Ly.roads.cols.w[f] * 0.1 || RW[c] || 3) + 2); });
    eachFeat(Ly.rails, (f, rings) => { if (Ly.rails.cols.tunnel[f]) return; thick(rings[0], 8); });
    eachFeat(Ly.buildings_extra, (f, rings) => scanFill(rings, DR, (row, a, b) => blk.fill(1, row * DR + a, row * DR + b + 1)));
    const S = m.q === 'high' ? 8 : m.q === 'mid' ? 11 : 15, n = Math.floor(T / S);
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const s = hh(tx * 4096 + i, tz * 4096 + j, 23), x = (i + 0.15 + 0.7 * (s & 255) / 255) * S, z = (j + 0.15 + 0.7 * ((s >>> 8) & 255) / 255) * S;
      const p = Math.floor(z / T * DR) * DR + Math.floor(x / T * DR), c = cls[p];
      if ((c !== 1 && c !== 15) || blk[p]) continue;
      // shluky jehličnanů: hrubý šum po 96 m
      const gx = Math.floor((x + tx * T) / 96), gz = Math.floor((z + tz * T) / 96), con = h01(gx, gz, 31) < 0.38;
      const r = ((s >>> 16) & 1023) / 1023;
      if (c === 15) { if (s & 1) add(3, x, z, 1.5 + 2 * r, s); else add(0, x, z, 4 + 4 * r, s); }
      else add(con ? 1 : 0, x, z, con ? 15 + 10 * r : 12 + 10 * r, s);
      nFill++;
    }
  }
  const out = [], tr = [];
  for (let k = 0; k < 4; k++) {
    const a = K[k], cnt = a.length / 8, p = new Float32Array(cnt * 4), c = new Uint8Array(cnt * 4);
    for (let i = 0; i < cnt; i++) { p[4 * i] = a[8 * i]; p[4 * i + 1] = a[8 * i + 1]; p[4 * i + 2] = a[8 * i + 2]; p[4 * i + 3] = a[8 * i + 3]; c[4 * i] = a[8 * i + 4]; c[4 * i + 1] = a[8 * i + 5]; c[4 * i + 2] = a[8 * i + 6]; c[4 * i + 3] = a[8 * i + 7]; }
    out.push({ p, c, n: cnt }); tr.push(p.buffer, c.buffer);
  }
  return [{ kinds: out, nIpr, nOsm, nFill }, tr];
}

// ---------- bitevní výřez (36-mapa2): data pro simulaci a geometrie budov jedním voláním ----------
// m = {cx, cz, half, q, ter:[{tx,tz,url}] (L3), bld:[{tx,tz,url,ipr}] (ipr = střechy IPR nebo null), osm:[{tx,tz,url}], trees:[{tx,tz,ipr,osm,areas,ter}]}
// Vše v lokálních souřadnicích bitvy (svět − (cx, cz)), střed a polovina jsou násobky 2 m, takže mřížka výšek leží přesně na vzorcích DMR 5G.
// Výsledek nemá žádnou náhodu: geometrie budov stejná jako v Mapě Prahy (bldGeom), záznamy RÚIAN, OSM prvky a stromy jen z dat a hashů.
const PICK = ['kod', 'vyuziti', 'podlazi', 'konstrukce', 'rok', 'byty', 'vytah', 'zastavena', 'area', 'foot', 'eave', 'ridge', 'roof', 'slope', 'hsrc', 'typ_so', 'flags', 'terr_range'];
async function fetchDec(url, dec) {
  const r = await fetch(url); if (!r.ok) throw new Error('HTTP ' + r.status + ' ' + url);
  return dec(await r.arrayBuffer());
}
async function opBattle(m) {
  SYNTH = m.q !== 'low'; NOPROPS = !!m.noprops; FAC2 = !m.nofac2; for (const k in ROOFCNT) ROOFCNT[k] = 0;
  const cx = m.cx, cz = m.cz, HW = m.half, X0 = cx - HW, Z0 = cz - HW, X1 = cx + HW, Z1 = cz + HW, tr = [];
  const r1 = v => Math.round(v * 10) / 10;
  // --- výšky: mřížka 2 m přímo ze vzorků L3
  const n = Math.round(2 * HW / 2) + 1, hF = new Float32Array(n * n).fill(NaN);
  const ters = await Promise.all(m.ter.map(t => fetchDec(t.url, b => G.PPTerrainDecode.decodeTile(b)).catch(() => null)));
  for (const t of ters) {
    if (!t) continue;
    const st = t.step, nx = t.nx;
    for (let r = 0; r < t.nz; r++) {
      const j = Math.round((t.z0 + r * st - Z0) / 2); if (j < 0 || j >= n) continue;
      for (let c = 0; c < nx; c++) {
        const i = Math.round((t.x0 + c * st - X0) / 2); if (i < 0 || i >= n) continue;
        const q = t.q[r * nx + c]; if (q !== 65535) hF[j * n + i] = Math.fround(t.offset + q * t.quant);   // jako PPTerrainDecode.heights (float64 → float32)
      }
    }
  }
  let miss = 0;
  for (let k = 0; k < hF.length; k++) if (hF[k] !== hF[k]) { miss++; hF[k] = k > 0 && hF[k - 1] === hF[k - 1] ? hF[k - 1] : 200; }
  tr.push(hF.buffer);
  // --- budovy RÚIAN: záznamy, půdorysy a geometrie (indexovaná, rozsahy vrcholů a trojúhelníků po budovách)
  const full = m.q !== 'low', g = new Geo(true), bskip = new Set(m.skip || []);   // dominanty ve výřezu: záznam zůstává (simulace), geometrii kreslí model
  const rec = {}; for (const k of PICK) rec[k] = [];
  const tel = [], cxs = [], czs = [], rOff = [0], rLen = [], xy = [], vr = [], trr = [], synA = [], ipA = [], mbl = [];
  const blds = await Promise.all(m.bld.map(t => fetchDec(t.url, b => G.PPBuildingsDecode.decodeTile(b)).catch(() => null)));
  // střechy IPR (jen plná LOD, URL posílá hlavní vlákno jen na mid/high): kód RÚIAN → dlaždice a index (budova může být v sousední dlaždici IPR)
  const it0 = performance.now(); for (const k in IPRST) IPRST[k] = 0;
  const iprs = full ? await Promise.all(m.bld.map(t => iprLoad(t.ipr))) : [], IPK = new Map();
  iprs.forEach((it, ti) => { if (it) for (let j = 0; j < it.n; j++) IPK.set(it.kod[j], j + 1e6 * ti); });
  const iprLoadMs = Math.round(performance.now() - it0);
  let iprMs = 0;
  for (const t of blds) {
    if (!t) continue;
    const R = t.rec, ox = t.tx * T, oz = t.tz * T, dx = ox - cx, dz = oz - cz;
    for (let i = 0; i < t.n; i++) {
      const rs = t.ringsOf(i), o = rs[0]; if (!o || o.count < 3) continue;
      let sx = 0, sz = 0;
      for (let k = 0; k < o.count; k++) { sx += t.verts[2 * (o.start + k)]; sz += t.verts[2 * (o.start + k) + 1]; }
      sx /= o.count; sz /= o.count;
      if (sx < X0 + 4 || sx > X1 - 4 || sz < Z0 + 4 || sz > Z1 - 4) continue;   // budova patří výřezu podle středu půdorysu
      const rings = [];
      for (const q of rs) { const r = new Array(q.count * 2); for (let k = 0; k < q.count; k++) { r[2 * k] = t.verts[2 * (q.start + k)] - ox; r[2 * k + 1] = t.verts[2 * (q.start + k) + 1] - oz; } rings.push(r); }
      const F = 150 + R.foot[i] * 0.1, E = F + R.eave[i] * 0.1, Rr = F + R.ridge[i] * 0.1;
      const v0 = g.nv, t0 = g.i.n / 3;
      LASTSYN = false; LASTINFO = null;
      let ip = null;
      if (IPK.size && !bskip.has(R.kod[i])) { const q = IPK.get(R.kod[i]); if (q !== undefined) { const it = iprs[Math.floor(q / 1e6)]; ip = { t: it, j: q % 1e6, ox: it.ox - ox, oz: it.oz - oz }; } }
      const ib0 = ip ? performance.now() : 0;
      if (!bskip.has(R.kod[i])) bldGeom(g, full, rings, R, i, F, E, Rr, t, ip);
      if (ip) iprMs += performance.now() - ib0;
      if (full && LASTINFO) mbl.push({ idx: tel.length, rings, dx, dz, F, E: LASTINFO.E !== undefined ? LASTINFO.E : E, info: LASTINFO, rok: R.rok[i] });
      synA.push(LASTSYN ? 1 : 0); ipA.push(LASTIPR ? 1 : 0); LASTIPR = false;
      const pa = g.p.a; for (let v = v0; v < g.nv; v++) { pa[3 * v] += dx; pa[3 * v + 2] += dz; }
      vr.push(v0, g.nv); trr.push(t0, g.i.n / 3);
      for (const k of PICK) rec[k].push(R[k][i]);
      tel.push(t.tel(i)); cxs.push(sx - cx); czs.push(sz - cz);
      for (const r of rings) { rLen.push(r.length / 2); for (let k = 0; k < r.length; k += 2) xy.push(r[k] + dx, r[k + 1] + dz); }
      rOff.push(rLen.length);
    }
  }
  // --- 3D detaily fasád (bldMods): mřížka 32 m půdorysů pro zakrytí sousedem, moduly do jednoho Float32Array
  const MOD = [], GC = 32, grid = new Map(), mbi = new Map();
  for (const b of mbl) {
    mbi.set(b.idx, b);
    let x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9;
    for (const r of b.rings) for (let k = 0; k < r.length; k += 2) { const x = r[k] + b.dx, z = r[k + 1] + b.dz; if (x < x0) x0 = x; if (x > x1) x1 = x; if (z < z0) z0 = z; if (z > z1) z1 = z; }
    b.bb = [x0, z0, x1, z1];
    for (let gx = Math.floor(x0 / GC); gx <= Math.floor(x1 / GC); gx++) for (let gz = Math.floor(z0 / GC); gz <= Math.floor(z1 / GC); gz++) { const key = gx * 65536 + gz; let a = grid.get(key); if (!a) grid.set(key, a = []); a.push(b); }
  }
  const near = (bi, x, z) => {
    const a = grid.get(Math.floor(x / GC) * 65536 + Math.floor(z / GC)); if (!a) return -1e9;
    let h = -1e9;
    for (const o of a) {
      if (o.idx === bi || x < o.bb[0] || x > o.bb[2] || z < o.bb[1] || z > o.bb[3]) continue;
      const lx = x - o.dx, lz = z - o.dz; if (!pip(o.rings, lx, lz)) continue;
      const y = minH(o.info.P, lx, lz) + (o.info.flat ? o.info.atika : 0) + 0.3; if (y > h) h = y;
    }
    return h;
  };
  if (!m.nodet) for (const b of mbl) bldMods(MOD, b, near);
  const mods = new Float32Array(MOD); tr.push(mods.buffer);
  const go = g.out(tr) || { pos: new Float32Array(0), nrm: new Int8Array(0), idx: new Uint32Array(0), col: new Uint8Array(0), fac: new Float32Array(0), nv: 0 };
  // atributy pro materiál bitvy (40-budovy): barva lineárně, uv = buňky oken, aFac = (výška římsy − y, třída fasády, semínko), aBase = výška nad patou
  const nv = go.nv, col = new Float32Array(nv * 3), uv = new Float32Array(nv * 2), fac = new Float32Array(nv * 3), base = new Float32Array(nv);
  for (let v = 0; v < nv; v++) {
    const ma = go.col[4 * v + 3], fc = ma >> 5, y = go.pos[3 * v + 1], fF = go.fac[4 * v + 3];
    col[3 * v] = lin(go.col[4 * v]); col[3 * v + 1] = lin(go.col[4 * v + 1]); col[3 * v + 2] = lin(go.col[4 * v + 2]);
    if (fc > 0) { uv[2 * v] = go.fac[4 * v]; uv[2 * v + 1] = go.fac[4 * v + 1]; } else { uv[2 * v] = 0.04; uv[2 * v + 1] = 0.04; }
    fac[3 * v] = fc > 0 ? go.fac[4 * v + 2] - y : 0;
    fac[3 * v + 1] = fc > 0 && fc < 5 ? fc + 8 * (Math.imul(Math.round(fF * 10), 2654435761) >>> 19) : fc;   // třída + 8 × hash budovy (13 b, noční okna)
    fac[3 * v + 2] = (ma & 31) / 32;
    const ab = y - go.fac[4 * v + 3], abM = FAC2 ? 999 : 9; base[v] = ab > abM ? abM : ab < -3 ? -3 : ab;   // v13.15: výška nad patou bez ořezu 9 m (kontaktní AO a písek u paty lineárně i u vysokých domů)
  }
  const B = { n: tel.length, tel, cx: new Float64Array(cxs), cz: new Float64Array(czs), rOff: new Uint32Array(rOff), rLen: new Uint32Array(rLen), xy: new Float64Array(xy),
    props: Object.assign({}, ROOFCNT), ipr: Object.assign({ tiles: iprs.filter(Boolean).length, ms: Math.round(iprMs), loadMs: iprLoadMs }, IPRST), mod: mods, modst: MODST, vr: new Uint32Array(vr), tr: new Uint32Array(trr), syn: new Uint8Array(synA), ipB: new Uint8Array(ipA), rec: {}, pos: go.pos, nrm: go.nrm, idx: go.idx, col, uv, fac, base, nv };
  for (const k of PICK) { B.rec[k] = Float64Array.from(rec[k]); tr.push(B.rec[k].buffer); }
  tr.push(B.cx.buffer, B.cz.buffer, B.rOff.buffer, B.rLen.buffer, B.xy.buffer, B.vr.buffer, B.tr.buffer, col.buffer, uv.buffer, fac.buffer, base.buffer, B.syn.buffer, B.ipB.buffer);
  // --- OSM: silnice, tratě, potoky, plochy, voda, popisky (prvky přes hranu dlaždice jsou v každé dlaždici zvlášť)
  const osm = await Promise.all(m.osm.map(t => fetchDec(t.url, b => G.PPVectorDecode.decodeTile(b)).catch(() => null)));
  const roads = [], rails = [], wways = [], areas = [], water = [], poi = [];
  const hit = (rings, mg) => { for (const r of rings) for (let k = 0; k < r.length; k += 2) if (r[k] > -HW - mg && r[k] < HW + mg && r[k + 1] > -HW - mg && r[k + 1] < HW + mg) return true; return false; };
  for (const t of osm) {
    if (!t) continue;
    const Ly = t.layers, dx = t.x0 - cx, dz = t.z0 - cz;
    const loc = rings => rings.map(r => { const o = new Array(r.length); for (let k = 0; k < r.length; k += 2) { o[k] = r1(r[k] + dx); o[k + 1] = r1(r[k + 1] + dz); } return o; });
    const str = (L, col, f) => { const s = L.cols[col] ? L.cols[col][f] : 0; return s ? L.strings[s - 1] : ''; };
    eachFeat(Ly.roads, (f, rings) => { const C = Ly.roads.cols, p = loc(rings); if (!hit(p, 80)) return; roads.push([C.cls[f], C.link ? C.link[f] : 0, C.bridge ? C.bridge[f] : 0, C.tunnel ? C.tunnel[f] : 0, p[0], C.id ? C.id[f] : 0, C.w ? C.w[f] : 0, C.lanes ? C.lanes[f] : 0, C.surf ? C.surf[f] : 0, C.oneway ? C.oneway[f] : 0, C.sub ? C.sub[f] : 0]); });   // 6. prvek = OSM id (výšky mostů, 39-mosty); 7.–11. šířka ×10, pruhy, povrch, jednosměrka, podtyp (jen pásy silnic, battleRoads)
    eachFeat(Ly.rails, (f, rings) => { const C = Ly.rails.cols, p = loc(rings); if (!hit(p, 80)) return; rails.push([C.cls[f], C.bridge ? C.bridge[f] : 0, C.tunnel ? C.tunnel[f] : 0, C.svc ? C.svc[f] : 0, p[0], C.id ? C.id[f] : 0]); });
    eachFeat(Ly.waterways, (f, rings) => { const C = Ly.waterways.cols, p = loc(rings); if (!hit(p, 80)) return; wways.push([C.cls[f], C.tunnel ? C.tunnel[f] : 0, p[0]]); });
    eachFeat(Ly.areas, (f, rings) => { const p = loc(rings); if (!hit(p, 300)) return; areas.push([Ly.areas.cols.cls[f], p]); });
    eachFeat(Ly.water, (f, rings) => { const p = loc(rings); if (!hit(p, 300)) return; water.push([Ly.water.cols.cls[f], p, str(Ly.water, 'name', f)]); });
    const P = Ly.poi;
    if (P) for (let f = 0; f < P.nfeat; f++) { const x = r1(P.x[f] + dx), z = r1(P.z[f] + dz); if (Math.abs(x) > HW - 20 || Math.abs(z) > HW - 20) continue; poi.push([P.cols.cls[f], str(P, 'name', f), str(P, 'val', f), x, z]); }
  }
  // --- stromy IPR + OSM + výplň lesů (stejně jako Mapa Prahy), v bitvě jen body uvnitř výřezu
  const trees = [];
  for (const tt of m.trees) {
    let res; try { res = (await opTrees(tt))[0]; } catch (e) { continue; }
    const dx = tt.tx * T - cx, dz = tt.tz * T - cz;
    res.kinds.forEach((K, k) => { for (let i = 0; i < K.n; i++) { const x = K.p[4 * i] + dx, z = K.p[4 * i + 2] + dz; if (Math.abs(x) < HW - 3 && Math.abs(z) < HW - 3) trees.push(r1(x), r1(z), k, Math.round(K.p[4 * i + 3] * 10) / 10); } });
  }
  const rd = m.roads === false ? null : battleRoads(roads, rails, xy, rLen, HW, cx, cz, m.q, tr);
  return [{ n, hF, miss, B, roads, rails, wways, areas, water, poi, trees, rd }, tr];
}

// ---------- silnice bitvy jako pásy (v13.13, js/44-silnice): vozovky, chodníky s obrubníky, tratě ----------
// Stejný styl pásu jako Mapa Prahy (aR = příčně −1..1, délka s, polovina šířky, kód = třída OSM + 64·pruhy + 1024·povrch + 16384·jednosměrka),
// šířky podle tříd bitvy (RW v 30-teren, stejné jako podklad groundCanvas a navigace). Geometrie je bez výšky: y = posun nad terénem (chodník +0,13),
// výšku z vykreslené sítě terénu a normály doplní hlavní vlákno (rdBuild). Pořadí trojúhelníků = pořadí kreslení (pás bez zápisu hloubky):
// pěšiny → vozovky od nejmenších → chodníky → tratě (tramvaj navrch). Části (parts) nesou index prvku (silnice k, trať NR + k), aby šly skrýt
// mosty s mostovkou (r.nt) a průchody, a obálku pro dlaždice. Nic náhodného: jen data, hash polohy (hh).
const BRW = [22, 12, 7, 4.5, 3.2, 1.6, 20];
const BRC = { 1: 0, 2: 0, 3: 1, 4: 1, 5: 2, 6: 2, 7: 2, 8: 2, 9: 3, 10: 3, 17: 3, 11: 4, 12: 5, 13: 5, 14: 5, 15: 5, 16: 5, 20: 6, 21: 6 };   // = M2RC (36-mapa2)
// historické jádro (svět W2): Staré Město s Josefovem, Malá Strana, Hradčany; bez povrchu v datech tam ulice tříd 2–4 dostanou kočičí hlavy, chodníky mozaiku
const HIST = [[500, -10380, 520, -11280, 800, -11440, 1250, -11520, 1620, -11380, 1820, -10950, 1720, -10600, 1350, -10470, 900, -10400],
  [260, -10640, 260, -11420, -60, -11470, -380, -11420, -470, -11100, -380, -10800, -100, -10620],
  [-100, -11470, -250, -11700, -1150, -11660, -1220, -11250, -620, -11200, -380, -11400]];
function pipF(P, x, z) { let c = false; const n = P.length / 2; for (let i = 0, j = n - 1; i < n; j = i++) { const xi = P[2 * i], zi = P[2 * i + 1], xj = P[2 * j], zj = P[2 * j + 1]; if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) c = !c; } return c; }
function clipRect(pts, X0, Z0, X1, Z1) {   // lomená čára → úseky uvnitř obdélníku (Liang–Barsky po úsečkách): {p, s (délka od začátku čáry), c0/c1 = konec uříznutý hranou}
  const out = []; let cur = null, acc = 0;
  for (let i = 0; i + 3 < pts.length; i += 2) {
    const x0 = pts[i], z0 = pts[i + 1], dx = pts[i + 2] - x0, dz = pts[i + 3] - z0, L = Math.hypot(dx, dz), P = [-dx, dx, -dz, dz], Qv = [x0 - X0, X1 - x0, z0 - Z0, Z1 - z0];
    let t0 = 0, t1 = 1, ok = true;
    for (let k = 0; k < 4 && ok; k++) { if (P[k] === 0) { if (Qv[k] < 0) ok = false; } else { const r = Qv[k] / P[k]; if (P[k] < 0) { if (r > t1) ok = false; else if (r > t0) t0 = r; } else { if (r < t0) ok = false; else if (r < t1) t1 = r; } } }
    if (ok && t1 > t0) {
      if (!cur || t0 > 0) { cur = { p: [x0 + dx * t0, z0 + dz * t0], s: acc + L * t0, c0: t0 > 0, c1: false }; out.push(cur); }
      cur.p.push(x0 + dx * t1, z0 + dz * t1); if (t1 < 1) { cur.c1 = true; cur = null; }
    } else cur = null;
    acc += L;
  }
  return out.filter(c => c.p.length >= 4);
}
function lineSmp(pts, dseg, s0) {   // vzorky po ≤ dseg m: poloha, normála × pokos (jako ribbon), délka (od s0)
  const n = pts.length / 2, OX = [], OZ = [], S = []; let s = s0 || 0;
  for (let i = 0; i < n; i++) {
    const px = pts[2 * i], pz = pts[2 * i + 1]; let nx = 0, nz = 0;
    if (i > 0) { const dx = px - pts[2 * i - 2], dz = pz - pts[2 * i - 1], L = Math.hypot(dx, dz) || 1; nx += -dz / L; nz += dx / L; }
    if (i < n - 1) { const dx = pts[2 * i + 2] - px, dz = pts[2 * i + 3] - pz, L = Math.hypot(dx, dz) || 1; nx += -dz / L; nz += dx / L; }
    const l = Math.hypot(nx, nz) || 1; nx /= l; nz /= l; let k = 1;
    if (i > 0 && i < n - 1) { const dx = px - pts[2 * i - 2], dz = pz - pts[2 * i - 1], L = Math.hypot(dx, dz) || 1, c = nx * (-dz / L) + nz * (dx / L); k = 1 / Math.max(0.5, c); }
    if (i > 0) s += Math.hypot(px - pts[2 * i - 2], pz - pts[2 * i - 1]);
    OX.push(nx * k); OZ.push(nz * k); S.push(s);
  }
  const o = { x: [], z: [], ox: [], oz: [], s: [], n: 0 };
  for (let i = 0; i < n - 1; i++) {
    const L = S[i + 1] - S[i]; if (L < 0.05 && i > 0) continue;
    const m = Math.max(1, Math.ceil(L / dseg));
    for (let q = (o.n ? 1 : 0); q <= m; q++) {
      const t = q / m; o.x.push(pts[2 * i] + (pts[2 * i + 2] - pts[2 * i]) * t); o.z.push(pts[2 * i + 1] + (pts[2 * i + 3] - pts[2 * i + 1]) * t);
      o.ox.push(OX[i] + (OX[i + 1] - OX[i]) * t); o.oz.push(OZ[i] + (OZ[i + 1] - OZ[i]) * t); o.s.push(S[i] + L * t); o.n++;
    }
  }
  return o;
}
class RB {   // pozice f32×3 (y = posun), normála i8×3, aR f32×4, aJ f32 (vzdálenost k přechodu), index u32
  constructor() { this.p = new Arr(Float32Array, 1 << 17); this.nm = new Arr(Int8Array, 1 << 17); this.r = new Arr(Float32Array, 1 << 17); this.j = new Arr(Float32Array, 1 << 15); this.i = new Arr(Uint32Array, 1 << 17); this.nv = 0; }
  v(x, y, z, nx, ny, nz, a, s, hw, code, jd) {
    const p = this.p; p.need(3); p.a[p.n++] = x; p.a[p.n++] = y; p.a[p.n++] = z;
    const n = this.nm; n.need(3); n.a[n.n++] = Math.round(nx * 127); n.a[n.n++] = Math.round(ny * 127); n.a[n.n++] = Math.round(nz * 127);
    const r = this.r; r.need(4); r.a[r.n++] = a; r.a[r.n++] = s; r.a[r.n++] = hw; r.a[r.n++] = code;
    const j = this.j; j.need(1); j.a[j.n++] = jd;
    return this.nv++;
  }
  t(a, b, c) { const i = this.i; i.need(3); i.a[i.n++] = a; i.a[i.n++] = b; i.a[i.n++] = c; }
}
// pás se sloupci po ≤ 4 m napříč (široké silnice sledují terén i příčně), jd[i] = vzdálenost vzorku k přechodu
function ribbonC(g, S, hw, code, jd) {
  const nc = Math.max(1, Math.ceil(2 * hw / 4)); let prev = -1;
  for (let i = 0; i < S.n; i++) {
    const x = S.x[i], z = S.z[i], ox = S.ox[i] * hw, oz = S.oz[i] * hw, j = jd ? jd[i] : 1e3, b = g.nv;
    for (let c = 0; c <= nc; c++) { const a = -1 + 2 * c / nc; g.v(x - a * ox, 0, z - a * oz, 0, 1, 0, a, S.s[i], hw, code, j); }
    if (prev >= 0) for (let c = 0; c < nc; c++) { g.t(prev + c, b + c, b + c + 1); g.t(prev + c, b + c + 1, prev + c + 1); }
    prev = b;
  }
}
const SWH = 0.13;   // výška obrubníku
function tq(g, a, b, c, d, nx, ny, nz) {   // čtyřúhelník a→b→c→d, přední strana ve směru (nx, ny, nz)
  const P = g.p.a, ux = P[3 * b] - P[3 * a], uy = P[3 * b + 1] - P[3 * a + 1], uz = P[3 * b + 2] - P[3 * a + 2], vx = P[3 * c] - P[3 * a], vy = P[3 * c + 1] - P[3 * a + 1], vz = P[3 * c + 2] - P[3 * a + 2];
  let w = (uy * vz - uz * vy) * nx + (uz * vx - ux * vz) * ny + (ux * vy - uy * vx) * nz;
  if (w === 0) { const ex = P[3 * d] - P[3 * a], ey = P[3 * d + 1] - P[3 * a + 1], ez = P[3 * d + 2] - P[3 * a + 2]; w = (vy * ez - vz * ey) * nx + (vz * ex - vx * ez) * ny + (vx * ey - vy * ex) * nz; }
  if (w >= 0) { g.t(a, b, c); g.t(a, c, d); } else { g.t(a, c, b); g.t(a, d, c); }
}
// chodník na straně sg (+1 = strana +normály, aR.x = −1) od vzorku i0 do i1: obrubník (svislá plocha k vozovce), dlažba, vnější hrana do terénu, čela
function sidewalk(g, S, i0, i1, sg, hw, sw, code, cap0, cap1) {
  let prev = -1;
  const cap = (i, dir) => {   // čelo chodníku (normála podél osy, ven z úseku)
    const x = S.x[i], z = S.z[i], ox = S.ox[i] * sg, oz = S.oz[i] * sg, l = Math.hypot(ox, oz) || 1;
    let tx = -oz / l, tz = ox / l; const j = Math.min(S.n - 1, i + 1), k = Math.max(0, i - 1), ax0 = S.x[j] - S.x[k], az0 = S.z[j] - S.z[k]; if ((tx * ax0 + tz * az0) * dir < 0) { tx = -tx; tz = -tz; }
    const ax = x + ox * hw, az = z + oz * hw, bx = x + ox * (hw + sw), bz = z + oz * (hw + sw), s = S.s[i];
    const a = g.v(ax, -0.02, az, tx, 0, tz, 0, s, sw, 63, 1e3), b = g.v(bx, -0.02, bz, tx, 0, tz, 1, s, sw, 63, 1e3), c = g.v(bx, SWH, bz, tx, 0, tz, 1, s, sw, 63, 1e3), d = g.v(ax, SWH, az, tx, 0, tz, 0, s, sw, 63, 1e3);
    tq(g, a, b, c, d, tx, 0, tz);
  };
  if (cap0) cap(i0, -1);
  for (let i = i0; i <= i1; i++) {
    const x = S.x[i], z = S.z[i], ox = S.ox[i] * sg, oz = S.oz[i] * sg, l = Math.hypot(ox, oz) || 1, nx = ox / l, nz = oz / l, s = S.s[i];
    const x0 = x + ox * hw, z0 = z + oz * hw, x1 = x + ox * (hw + sw), z1 = z + oz * (hw + sw), b = g.nv;
    g.v(x0, 0, z0, -nx, 0, -nz, 0, s, sw, 63, 1e3); g.v(x0, SWH, z0, -nx, 0, -nz, 0, s, sw, 63, 1e3);   // obrubník: dole, nahoře (normála k vozovce)
    g.v(x0, SWH, z0, 0, 1, 0, 0, s, sw, code, 1e3); g.v(x1, SWH, z1, 0, 1, 0, 1, s, sw, code, 1e3);       // dlažba
    g.v(x1, SWH, z1, nx, 0, nz, 1, s, sw, 63, 1e3); g.v(x1, -0.25, z1, nx, 0, nz, 1, s, sw, 63, 1e3);    // vnější hrana dolů pod terén
    if (prev >= 0) {
      tq(g, prev, b, b + 1, prev + 1, -nx, 0, -nz);          // obrubník
      tq(g, prev + 2, b + 2, b + 3, prev + 3, 0, 1, 0);      // dlažba
      tq(g, prev + 5, b + 5, b + 4, prev + 4, nx, 0, nz);    // vnější hrana
    }
    prev = b;
  }
  if (cap1) cap(i1, 1);
}
function battleRoads(roads, rails, bxy, rLen, HW, cx, cz, q, tr) {
  const t0 = performance.now(), low = q === 'low', g = new RB(), parts = [];
  const hist = HIST.map(P => P.map((v, k) => k % 2 ? v - cz : v - cx));
  const inHist = (x, z) => hist.some(P => pipF(P, x, z));
  // dlaždice kreslení (≈ 1 km, ořez pohledem v hlavním vlákně): každý pás se ořízne na dlaždice, ať se překryvy řeší uvnitř jedné sítě
  const NT = Math.max(1, Math.round(2 * HW / 1000)), TS = 2 * HW / NT;
  const tiles = pts => {   // [{p, s, c0, c1, t}] po dlaždicích
    let x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9; for (let k = 0; k < pts.length; k += 2) { x0 = Math.min(x0, pts[k]); x1 = Math.max(x1, pts[k]); z0 = Math.min(z0, pts[k + 1]); z1 = Math.max(z1, pts[k + 1]); }
    const out = [], i0 = Math.max(0, Math.floor((x0 + HW) / TS)), i1 = Math.min(NT - 1, Math.floor((x1 + HW) / TS)), j0 = Math.max(0, Math.floor((z0 + HW) / TS)), j1 = Math.min(NT - 1, Math.floor((z1 + HW) / TS));
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) for (const c of clipRect(pts, -HW + i * TS, -HW + j * TS, -HW + (i + 1) * TS, -HW + (j + 1) * TS)) { c.t = j * NT + i; out.push(c); }
    return out;
  };
  const bcls = r => { let c = BRC[r[0]]; if (c === undefined) return -1; if (c === 0 && r[1]) c = 1; return c; };
  const sepW = r => (r[0] === 12 && r[10] !== 2) || r[0] === 15;   // samostatný chodník nebo cyklostezka (ne přechod)
  // rastr 2 m: bit 1 = obrys budovy, bit 2 = samostatný chodník / cyklostezka v OSM, bit 4 = vozovka (třídy bitvy 0–3)
  const GM = HW + 60, GS = 2, GN = Math.ceil(2 * GM / GS), R = new Uint8Array(GN * GN);
  const mark = (x, z, b) => { const i = Math.floor((x + GM) / GS), j = Math.floor((z + GM) / GS); if (i >= 0 && j >= 0 && i < GN && j < GN) R[j * GN + i] |= b; };
  const markSeg = (x0, z0, x1, z1, b) => { const L = Math.hypot(x1 - x0, z1 - z0), m = Math.max(1, Math.ceil(L)); for (let k = 0; k <= m; k++) mark(x0 + (x1 - x0) * k / m, z0 + (z1 - z0) * k / m, b); };
  const rget = (x, z) => { const i = Math.floor((x + GM) / GS), j = Math.floor((z + GM) / GS); return i >= 0 && j >= 0 && i < GN && j < GN ? R[j * GN + i] : 0; };
  if (!low) {
    let vo = 0;
    for (const n of rLen) { for (let k = 0; k < n; k++) { const a = vo + k, b = vo + (k + 1) % n; markSeg(bxy[2 * a], bxy[2 * a + 1], bxy[2 * b], bxy[2 * b + 1], 1); } vo += n; }
    for (const r of roads) if (sepW(r)) { const p = r[4]; for (let k = 0; k + 3 < p.length; k += 2) markSeg(p[k], p[k + 1], p[k + 2], p[k + 3], 2); }
    for (const r of roads) {
      const c = bcls(r); if (c < 0 || c > 3 || r[3] === 1 || r[3] === 3) continue;
      const p = r[4], h = BRW[c] / 2;
      for (let k = 0; k + 3 < p.length; k += 2) { const x0 = p[k], z0 = p[k + 1], x1 = p[k + 2], z1 = p[k + 3], L = Math.hypot(x1 - x0, z1 - z0) || 1, nx = -(z1 - z0) / L, nz = (x1 - x0) / L;
        for (let o = -h + 0.5; o <= h - 0.5; o += 1.5) markSeg(x0 + nx * o, z0 + nz * o, x1 + nx * o, z1 + nz * o, 4); }
    }
  }
  // samostatný chodník podél vozovky (většina vzorků má do 7 m vozovku): kreslí se jako dlažba chodníku, ne jako pěšina
  const alongRoad = p => { const S = lineSmp(p, 4, 0); let n = 0; for (let i = 0; i < S.n; i++) { const l = Math.hypot(S.ox[i], S.oz[i]) || 1, nx = S.ox[i] / l, nz = S.oz[i] / l; let hit = false; for (let d = 1; d <= 7 && !hit; d += 1) if ((rget(S.x[i] + nx * d, S.z[i] + nz * d) & 4) || (rget(S.x[i] - nx * d, S.z[i] - nz * d) & 4)) hit = true; if (hit) n++; } return n * 2 >= S.n; };
  // křižovatky: stupeň uzlu (konec úseku 1, vnitřní bod 2) přes vozovky tříd bitvy 0–3; ≥ 3 = křižovatka (dva navazující konce nejsou)
  const key = (x, z) => Math.round(x * 10) * 131072 + Math.round(z * 10);
  const deg = new Map();
  roads.forEach(r => {
    const c = bcls(r); if (c < 0 || c > 3 || r[3] === 1 || r[3] === 3) return;
    const p = r[4], n = p.length / 2, hw = BRW[c] / 2;
    for (let k = 0; k < n; k++) { const kk = key(p[2 * k], p[2 * k + 1]); let J = deg.get(kk); if (!J) deg.set(kk, J = { d: 0, hw: 0, x: p[2 * k], z: p[2 * k + 1] }); J.d += (k === 0 || k === n - 1) ? 1 : 2; if (hw > J.hw) J.hw = hw; }
  });
  const JG = new Map(), JC = 48;
  deg.forEach(J => { if (J.d < 3) return; J.z1 = (hh(Math.round(J.x * 10), Math.round(J.z * 10), 7) % 100) < 70; const k = Math.floor(J.x / JC) * 65536 + Math.floor(J.z / JC); let a = JG.get(k); if (!a) JG.set(k, a = []); a.push(J); });
  const nearJ = (x, z, cb) => { const gx = Math.floor(x / JC), gz = Math.floor(z / JC); for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) { const L = JG.get((gx + a) * 65536 + gz + b); if (L) for (const J of L) cb(J, Math.hypot(J.x - x, J.z - z)); } };
  // pořadí kreslení vozovek: pěšiny (5), polní cesty (4), dráhy (6), obslužné (3), místní (2), hlavní (1), dálnice (0)
  const ORD = [6, 4, 2, 3, 1, 0, 5], side = [];   // ORD[c] = pořadí třídy c
  const list = [];
  roads.forEach((r, k) => { const c = bcls(r); if (c < 0 || r[3] === 1 || r[3] === 3) return; list.push([ORD[c], k, c]); });
  list.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const part = (ref, i0, v0, t) => {   // část = souvislý úsek indexů jednoho prvku v dlaždici t; vrcholy v0..v1 (obálku a výšky dopočítá hlavní vlákno)
    if (g.i.n === i0) return;
    parts.push(ref, i0, g.i.n, v0, g.nv, t);
  };
  let nSw = 0, lenSw = 0; const ST = [0, 0, 0, 0, 0];   // vzorky stran: celkem, zástavba, zmapovaný chodník, křižovatka, chodník
  for (const [, k, c] of list) {
    const r = roads[k], cls = r[0], sub = r[10];
    const hist0 = inHist(r[4][0], r[4][1]) || inHist(r[4][r[4].length - 2], r[4][r[4].length - 1]);
    let surf = r[8]; if (!surf && hist0 && c >= 2 && c <= 4 && cls !== 9) surf = 3;
    if (low && c > 3) continue;
    const hw = BRW[c] / 2, swVar = hist0 ? 1 : (c === 1 ? 0 : (hh(k, cls, 11) % 10 < 3 ? 2 : 0));
    let code = cls + 64 * Math.min(7, r[7] || 0) + 1024 * surf + 16384 * (r[9] ? 1 : 0);
    if (!low && sepW(r) && (sub === 1 || alongRoad(r[4]))) code = 62 + 64 * (swVar + 4);   // samostatný chodník u vozovky (+4 = plochý pás, aR.x −1..1): dlažba chodníku (bez obrubníku, v úrovni terénu)
    const wantSw = !low && (c === 1 || c === 2) && cls !== 8;   // chodníky: hlavní a místní ulice v zástavbě (ne obytná zóna, obslužné, pěší zóna)
    // navazující konec (uzel sdílí jiná vozovka): pás se prodlouží o polovinu šířky, ať v lomu mezi dvěma úseky nezůstane klínová mezera
    let P = r[4];
    if (c <= 4) {
      const n = P.length / 2, ex = hw * 0.9, ext = (i, j) => { const J = deg.get(key(P[2 * i], P[2 * i + 1])); if (!J || J.d < 2) return null; const dx = P[2 * i] - P[2 * j], dz = P[2 * i + 1] - P[2 * j + 1], L = Math.hypot(dx, dz); return L > 0.5 ? [P[2 * i] + dx / L * ex, P[2 * i + 1] + dz / L * ex] : null; };
      const a = ext(0, 1), b = ext(n - 1, n - 2);
      if (a || b) { P = (a ? a : []).concat(P, b ? b : []); }
    }
    for (const pc of tiles(P)) {
      const S = lineSmp(pc.p, 4, pc.s), n = S.n; if (n < 2) continue;
      let jd = null, okL = null, okR = null;
      if (wantSw) {
        const sw = c === 1 ? 3.0 : 2.2, bL = new Uint8Array(n), bR = new Uint8Array(n), mL = new Uint8Array(n), mR = new Uint8Array(n), cut = new Uint8Array(n); jd = new Float32Array(n).fill(1e3);
        for (let i = 0; i < n; i++) {
          const x = S.x[i], z = S.z[i], l = Math.hypot(S.ox[i], S.oz[i]) || 1, nx = S.ox[i] / l, nz = S.oz[i] / l;
          for (let d = hw + 1; d <= 25; d += 1.5) { if (rget(x + nx * d, z + nz * d) & 1) bL[i] = 1; if (rget(x - nx * d, z - nz * d) & 1) bR[i] = 1; if (bL[i] && bR[i]) break; }
          for (let d = hw - 0.5; d <= hw + 5; d += 1) { if (rget(x + nx * d, z + nz * d) & 2) mL[i] = 1; if (rget(x - nx * d, z - nz * d) & 2) mR[i] = 1; }
          nearJ(x, z, (J, d) => { const rc = J.hw + sw + 0.8; if (d < rc) cut[i] = 1; if (J.z1 && c <= 2) jd[i] = Math.min(jd[i], d - rc); });
        }
        const dil = b => { const o = new Uint8Array(n); for (let i = 0; i < n; i++) o[i] = b[i] || (i > 0 && b[i - 1]) || (i < n - 1 && b[i + 1]) ? 1 : 0; return o; };
        const BL = dil(bL), BR = dil(bR);
        okL = new Uint8Array(n); okR = new Uint8Array(n);
        for (let i = 0; i < n; i++) { okL[i] = BL[i] && !mL[i] && !cut[i] ? 1 : 0; okR[i] = BR[i] && !mR[i] && !cut[i] ? 1 : 0; if (!BL[i] && !BR[i]) jd[i] = 1e3;
          ST[0] += 2; ST[1] += BL[i] + BR[i]; ST[2] += mL[i] + mR[i]; ST[3] += 2 * cut[i]; ST[4] += okL[i] + okR[i]; }
        side.push({ S, okL, okR, hw, sw, code: 62 + 64 * swVar, ref: k, t: pc.t, c0: pc.c0, c1: pc.c1 });
      }
      const i0 = g.i.n, v0 = g.nv; ribbonC(g, S, hw, code, jd); part(k, i0, v0, pc.t);
    }
  }
  // chodníky (po všech vozovkách, ať je křižující vozovka nepřekreslí)
  for (const W of side) {
    for (const [ok, sg] of [[W.okL, 1], [W.okR, -1]]) {
      let i = 0; const n = W.S.n;
      while (i < n) {
        if (!ok[i]) { i++; continue; }
        let j = i; while (j + 1 < n && ok[j + 1]) j++;
        if (j > i) { const i0 = g.i.n, v0 = g.nv; sidewalk(g, W.S, i, j, sg, W.hw, W.sw, W.code, !(i === 0 && W.c0), !(j === n - 1 && W.c1)); part(W.ref, i0, v0, W.t); nSw++; lenSw += W.S.s[j] - W.S.s[i]; }
        i = j + 1;
      }
    }
  }
  // tratě (jako m2Assemble: bez tunelů, metra, lanovky a monorailu), tramvaj v ulici navrch
  const NR = roads.length, RL = [];
  rails.forEach((r, k) => { if (r[2] || r[0] === 4 || r[0] === 6 || r[0] === 7) return; RL.push([r[0] === 2 || r[0] === 3 ? 1 : 0, k]); });
  RL.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  for (const [, k] of RL) {
    if (low) break;
    const r = rails[k], hw = (RAILW[r[0]] || 3) / 2 * (r[3] ? 0.85 : 1);
    for (const pc of tiles(r[4])) { const S = lineSmp(pc.p, 4, pc.s); if (S.n < 2) continue; const i0 = g.i.n, v0 = g.nv; ribbonC(g, S, hw, 30 + r[0], null); part(NR + k, i0, v0, pc.t); }
  }
  if (!g.nv) return null;
  const o = { pos: g.p.out(), nrm: g.nm.out(), ar: g.r.out(), jd: g.j.out(), idx: g.i.out(), nv: g.nv, parts: Float64Array.from(parts), nt: NT, ts: TS, nr: NR, nl: rails.length, sw: nSw, swLen: Math.round(lenSw), swSt: ST, ms: Math.round(performance.now() - t0) };
  tr.push(o.pos.buffer, o.nrm.buffer, o.ar.buffer, o.jd.buffer, o.idx.buffer, o.parts.buffer);
  return o;
}

const OPS = { bld: opBld, osm: opOsm, trees: opTrees, battle: opBattle };
export async function run(m) { return OPS[m.op](m); }
export { scanFill, triangulate, clipHP, roofPlanes, bldGeom, Geo };

if (typeof WorkerGlobalScope !== 'undefined' && G instanceof WorkerGlobalScope) {
  G.onmessage = function (e) {
    const m = e.data, t0 = performance.now();
    if (m && m.op === 'cfg') { SKIP = new Set(m.skip || []); return; }   // nastavení bez odpovědi
    run(m).then(([res, tr]) => { res.id = m.id; res.ok = true; res.ms = performance.now() - t0; G.postMessage(res, tr); })
      .catch(err => G.postMessage({ id: m.id, ok: false, why: String(err && err.message || err) }));
  };
}
