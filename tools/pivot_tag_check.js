// The violet gizmo (pivot placed by hand) says under itself that it moves only the pivot, and the words follow it.
//   set WEB=<folder app\Simpler\web with a scene.glb>   node tools\pivot_tag_check.js      → PIVOTTAG_OK / PIVOTTAG_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.env.WEB || '/tmp/lt/new'; const port = 9400 + Math.floor(Math.random() * 80);
const srv = http.createServer((q, r) => { const f = path.join(root, decodeURIComponent(q.url.split('?')[0])); fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': f.endsWith('.js') ? 'text/javascript' : f.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); r.end(d); }); });
srv.listen(port, async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pg = await b.newPage({ viewport: { width: 900, height: 600 } }); const bad = []; pg.on('pageerror', (e) => bad.push('page error: ' + e.message));
  await pg.goto(`http://localhost:${port}/viewer.html?test=1&glb=/scene.glb`); await pg.waitForFunction(() => window.simplerLoaded, null, { timeout: 90000 });
  await pg.waitForTimeout(3000);
  const TEXT = ['Sposta solo il pivot', 'Moves only the pivot'];
  const read = () => pg.evaluate((TEXT) => { const D = window.__dbg, T = D.THREE;
    const el = [...document.querySelectorAll('div')].find((d) => d.children.length === 0 && TEXT.some((t) => (d.textContent || '').startsWith(t)));
    const p = D.pivot.getWorldPosition(new T.Vector3()).project(D.camera); const c = D.renderer.domElement.getBoundingClientRect();
    const g = { x: c.left + (p.x + 1) / 2 * c.width, y: c.top + (1 - p.y) / 2 * c.height };
    if (!el || getComputedStyle(el).display === 'none') return { shown: false, g };
    const r = el.getBoundingClientRect(); return { shown: true, g, cx: r.left + r.width / 2, top: r.top, w: r.width, events: getComputedStyle(el).pointerEvents }; }, TEXT);
  const ids = await pg.evaluate(() => { const D = window.__dbg; return [...D.byId.keys()].filter((k) => !D.lights.has(k)); });
  await pg.evaluate((id) => window.__dbg.onMessage({ type: 'select', ids: [id], primary: id }), ids[0]);
  await pg.waitForTimeout(600);
  let s = await read(); if (s.shown) bad.push('the words are shown with the normal gizmo');
  await pg.evaluate(() => window.__dbg.onMessage({ type: 'pivotEdit', on: true })); await pg.waitForTimeout(600);
  const under = (s, when) => { if (!s.shown) { bad.push('no words under the violet gizmo ' + when); return; }
    if (Math.abs(s.cx - s.g.x) > 3) bad.push(`words not centred on the gizmo ${when} (${s.cx.toFixed(0)} against ${s.g.x.toFixed(0)})`);
    if (!(s.top > s.g.y + 15 && s.top < s.g.y + 260)) bad.push(`words not under the gizmo ${when} (top ${s.top.toFixed(0)}, gizmo ${s.g.y.toFixed(0)})`);
    if (s.events !== 'none') bad.push('the words take the clicks of the view'); };
  s = await read(); under(s, 'when turned on'); const first = s;
  // the view turns and moves: the words stay with the gizmo
  await pg.evaluate(() => { const D = window.__dbg, T = D.THREE; const p = D.pivot.getWorldPosition(new T.Vector3());
    const right = new T.Vector3().setFromMatrixColumn(D.camera.matrixWorld, 0).multiplyScalar(D.camera.position.distanceTo(p) * 0.25);
    D.camera.position.add(right); D.orbit.target.add(right); D.orbit.update(); });
  await pg.waitForTimeout(600);
  s = await read(); under(s, 'after the view moved');
  if (first.shown && s.shown && Math.abs(first.cx - s.cx) < 20) bad.push('the test did not move the gizmo on the screen');
  await pg.evaluate(() => window.__dbg.onMessage({ type: 'pivotEdit', on: false })); await pg.waitForTimeout(600);
  s = await read(); if (s.shown) bad.push('the words stay after the violet gizmo is turned off');
  console.log(bad.length ? 'PIVOTTAG_FAIL: ' + bad.join('; ') : 'PIVOTTAG_OK: the words are under the violet gizmo, follow it and go away with it');
  process.exitCode = bad.length ? 1 : 0; await b.close(); srv.close(); });
