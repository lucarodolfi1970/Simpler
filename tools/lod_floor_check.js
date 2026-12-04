// (1.79.3, from the DEV 1.80.47) The lighter levels of the real-time view (lodworker.js) never go under 600 / 250 / 100
// triangles for solid models: a model already light (a low-poly rock of about a thousand triangles) became, at 2%, twenty
// triangles in a star - green stars instead of rocks seen from afar. A big model keeps its usual levels (30%, 8%, 2%).
//   set WEB=<folder app\Simpler\web>   node tools\lod_floor_check.js      → LODFLOOR_OK / LODFLOOR_FAIL
const path = require('path'), url = require('url');
const root = process.env.WEB || '/tmp/lt/new';
function sphere(rings, segs) {      // one closed surface: rings × segs quads, triangles = 2 * rings * segs
  const pos = [], idx = [];
  for (let i = 0; i <= rings; i++) for (let j = 0; j <= segs; j++) {
    const t = Math.PI * i / rings, p = 2 * Math.PI * j / segs;
    pos.push(Math.sin(t) * Math.cos(p) * (1 + 0.1 * Math.sin(5 * p)), Math.cos(t), Math.sin(t) * Math.sin(p));
  }
  const w = segs + 1;
  for (let i = 0; i < rings; i++) for (let j = 0; j < segs; j++) {
    const a = i * w + j, b = a + 1, c = a + w, d = c + 1;
    idx.push(a, c, b, b, c, d);
  }
  return { position: new Float32Array(pos), index: new Uint32Array(idx) };
}
(async () => {
  const bad = [];
  try {
    const mod = await import(url.pathToFileURL(path.join(root, 'lodworker.js')).href);
    const { MeshoptSimplifier } = await import(url.pathToFileURL(path.join(root, 'lib/meshopt/meshopt_simplifier.js')).href);
    await MeshoptSimplifier.ready;
    const small = sphere(24, 32);            // 1536 triangles
    const r1 = mod.make({ key: 'rock', ...small, attrs: {} });
    console.log('LODFLOOR light model', small.index.length / 3, 'triangles -> levels', r1.tris || r1.levels.map((l) => l.index.length / 3));
    const t1 = (r1.tris || []).slice(-3);
    const floor = [600, 250, 100];
    t1.forEach((t, i) => { if (t < floor[i] * 0.9) bad.push(`a light model goes down to ${t} triangles at level ${i + 1} (floor ${floor[i]})`); });
    const big = sphere(100, 120);            // 24000 triangles
    const r2 = mod.make({ key: 'big', ...big, attrs: {} });
    const t2 = (r2.tris || []).slice(-3);
    console.log('LODFLOOR big model', big.index.length / 3, 'triangles -> levels', t2);
    if (t2[2] > 24000 * 0.05) bad.push(`a big model no longer gets light levels (${t2})`);
  } catch (e) { bad.push('error ' + e.message); }
  console.log(bad.length ? 'LODFLOOR_FAIL: ' + bad.join('; ') : 'LODFLOOR_OK: light models keep enough triangles in their lighter levels; big ones as before');
})();
