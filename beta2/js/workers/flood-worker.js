// Beta2 – worker povodně (modulový worker): stáhne a dekóduje dlaždice záplavových území IPR (PVT1, dataset flood) a rasterizuje je
// na navigační mřížku bitvy (43-povoden). Výsledek: Uint8Array nc × nc (řádek = z, sloupec = x, buňka cs m od rohu −half) se stupněm,
// od kterého buňka zaplavuje: 1 = Q5, 2 = Q20, 3 = Q100, 4 = rozliv 2013 (0 = nikdy; platí nejnižší stupeň ze všech vrstev, které buňku pokrývají).
// Zpráva: {urls:[url], cx, cz, half, nc, cs} (cx, cz = střed výřezu ve světě W2). Odpověď: {ok:true, lv} nebo {ok:false, why}.
// Rasterizace je řádková (even-odd, střed buňky), čistá aritmetika bez náhody: výsledek je ve všech prohlížečích stejný.
import '../../../pipeline/js/vector_decode.js';

const G = globalThis;
const LAYERS = [['rozliv2013', 4], ['q100', 3], ['q20', 2], ['q5', 1]];

function fillFeature(mask, rings, nc, cs, half) {
  // rings = [[x0,z0,x1,z1,…]] lokální souřadnice výřezu (m); vyplní mask podle even-odd
  let zlo = 1e18, zhi = -1e18;
  for (const r of rings) for (let k = 1; k < r.length; k += 2) { if (r[k] < zlo) zlo = r[k]; if (r[k] > zhi) zhi = r[k]; }
  const j0 = Math.max(0, Math.floor((zlo + half) / cs) - 1), j1 = Math.min(nc - 1, Math.ceil((zhi + half) / cs) + 1);
  const xs = [];
  for (let j = j0; j <= j1; j++) {
    const zr = (j + 0.5) * cs - half;
    xs.length = 0;
    for (const r of rings) {
      const n = r.length >> 1;
      for (let a = 0, b = n - 1; a < n; b = a++) {
        const za = r[2 * a + 1], zb = r[2 * b + 1];
        if ((za <= zr) !== (zb <= zr)) xs.push(r[2 * a] + (zr - za) * (r[2 * b] - r[2 * a]) / (zb - za));
      }
    }
    if (xs.length < 2) continue;
    xs.sort((p, q) => p - q);
    for (let t = 0; t + 1 < xs.length; t += 2) {
      const ia = Math.max(0, Math.ceil((xs[t] + half) / cs - 0.5)), ib = Math.min(nc, Math.ceil((xs[t + 1] + half) / cs - 0.5));
      for (let i = ia; i < ib; i++) mask[j * nc + i] = 1;
    }
  }
}

async function run(m) {
  const { nc, cs, half, cx, cz } = m;
  const lv = new Uint8Array(nc * nc);
  const tiles = await Promise.all(m.urls.map(u => fetch(u).then(r => r.ok ? r.arrayBuffer() : null).then(b => b && G.PPVectorDecode.decodeTile(b)).catch(() => null)));
  if (tiles.some(t => !t)) throw new Error('chybí nebo je poškozená dlaždice záplav (' + tiles.filter(t => !t).length + ' z ' + tiles.length + ')');
  const mask = new Uint8Array(nc * nc);
  for (const [name, L] of LAYERS) {
    mask.fill(0);
    for (const t of tiles) {
      const Ly = t && t.layers[name];
      if (!Ly || Ly.kind !== 3) continue;
      let vi = 0, ri = 0;
      for (let f = 0; f < Ly.nfeat; f++) {
        const rings = [];
        for (let q = 0; q < Ly.ringCounts[f]; q++) {
          const n = Ly.ringVerts[ri++], a = new Float64Array(2 * n);
          for (let v = 0; v < n; v++) { a[2 * v] = t.x0 + Ly.x[vi + v] - cx; a[2 * v + 1] = t.z0 + Ly.z[vi + v] - cz; }
          vi += n;
          rings.push(a);
        }
        fillFeature(mask, rings, nc, cs, half);
      }
    }
    for (let k = 0; k < mask.length; k++) if (mask[k] && (lv[k] === 0 || L < lv[k])) lv[k] = L;
  }
  return lv;
}

G.onmessage = function (e) {
  const m = e.data;
  run(m).then(lv => G.postMessage({ ok: true, lv }, [lv.buffer])).catch(err => G.postMessage({ ok: false, why: String(err && err.message || err) }));
};
