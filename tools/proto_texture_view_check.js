// (1.88.12) A library model drawn from its prototype keeps the textured material of its glTF when the material of
// Simpler sent with it (paint/proto «mats») has no colour picture: before, the material was replaced by a plain one
// (white birches in the real-time view, green in the path tracing). With its picture, Simpler's material is used.
// Fixture: leaf_proto.glb (a plane with the material «Leaf», a green picture).
//   set WEB=<folder app\Simpler\web>   node tools\proto_texture_view_check.js      → PROTOTEX_OK / PROTOTEX_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.env.WEB || '/tmp/lt/new'; const port = 9300 + Math.floor(Math.random() * 80);
const fix = path.join(__dirname, 'fixtures');
let mats = {};
const srv = http.createServer((q, r) => {
  const u = new URL(q.url, 'http://x');
  const cors = { 'Access-Control-Allow-Origin': '*' };
  if (u.pathname === '/eng/paint/proto') { r.writeHead(200, { 'Content-Type': 'application/json', ...cors }); r.end(JSON.stringify({ state: 'done', key: u.searchParams.get('key') || 'k1', file: 'leaf_proto.glb', mats })); return; }
  if (u.pathname === '/eng/paint/proto.glb') { r.writeHead(200, { 'Content-Type': 'model/gltf-binary', ...cors }); r.end(fs.readFileSync(path.join(fix, 'leaf_proto.glb'))); return; }
  if (u.pathname.startsWith('/eng/')) { r.writeHead(200, { 'Content-Type': 'application/json', ...cors }); r.end('{}'); return; }
  const p = decodeURIComponent(u.pathname);
  const f = p.startsWith('/fixtures/') ? path.join(fix, p.slice(10)) : path.join(root, p);
  fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': f.endsWith('.js') ? 'text/javascript' : f.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); r.end(d); });
}).listen(port, async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pg = await b.newPage({ viewport: { width: 900, height: 600 } }); const bad = []; pg.on('pageerror', (e) => bad.push('page error: ' + e.message));
  try {
    await pg.goto(`http://localhost:${port}/viewer.html?test=1&glb=/fixtures/floor_cube.glb&engine=${encodeURIComponent(`http://localhost:${port}/eng/`)}`);
    await pg.waitForFunction(() => window.simplerLoaded, null, { timeout: 90000 }); await pg.waitForTimeout(1000);
    const piece = async (id, key) => {
      await pg.evaluate(([id, key]) => { const D = window.__dbg, T = D.THREE; const n = new T.Object3D(); n.userData.simpler_id = id;
        D.root.add(n); n.updateMatrixWorld(true); D.byId.set(id, n); D.scatterAdopt(n, 'm_' + key, false, key); }, [id, key]);
      await pg.waitForFunction((key) => { const P = window.__dbg.scatter.protos.get(key); return P && P.state === 'ready'; }, key, { timeout: 60000 });
      return pg.evaluate((key) => { const m = window.__dbg.scatter.protos.get(key).parts[0].mat; return { name: m.name, map: !!m.map, white: m.color ? m.color.getHexString() : '' }; }, key);
    };
    // Simpler's material without its picture: the export's textured one stays
    mats = { Leaf: { name: 'Leaf', simpler: true, color: [1, 1, 1], maps: { color: null }, uv: {} } };
    const a = await piece('p1', 'kA');
    if (!a.map) bad.push(`with Simpler's material missing its picture the prototype drew «${a.name}» plain (${a.white}): the texture is lost`);
    // with its picture: Simpler's material is used (its own map, loaded by the view)
    mats = { Leaf: { name: 'Leaf', simpler: true, color: [0.5, 0.5, 0.5], maps: { color: { image: 'Birch_Leaf', rev: 'r1', channel: '', invert: false, strength: 1, color: true, scale: 1 } }, uv: {} } };
    const c = await piece('p2', 'kB');
    if (c.white === 'ffffff') bad.push('with its picture Simpler\'s material was not used');
    console.log('PROTOTEX without the picture:', JSON.stringify(a), 'with it:', JSON.stringify(c));
  } catch (e) { bad.push('error ' + e.message); }
  console.log(bad.length ? 'PROTOTEX_FAIL: ' + bad.join('; ') : 'PROTOTEX_OK a prototype keeps its textured material when Simpler\'s has no picture; with one it is used');
  await b.close(); srv.close();
});
