// (1.79.3) «update late» - the time from a message of the app to the picture that shows it - is looked at only once the
// first scene is shown. At the start of Simpler «init» waits for the first scene behind the splash screen: every start
// wrote «update late: init» (3-4 s, up to 54 s), in the diagnostics of 34 users of 62 the first problem, which nobody
// had seen. After the first scene a message drawn late is still written. Fixture: floor_cube.glb.
//   set WEB=<folder app\Simpler\web>   node tools\startup_late_check.js      → STARTLATE_OK / STARTLATE_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.env.WEB || '/tmp/lt/new'; const port = 9300 + Math.floor(Math.random() * 80);
const fix = path.join(__dirname, 'fixtures');
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  const f = u.startsWith('/fixtures/') ? path.join(fix, u.slice(10)) : path.join(root, u);
  fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': f.endsWith('.js') ? 'text/javascript' : f.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); r.end(d); });
});
srv.listen(port, async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pg = await b.newPage({ viewport: { width: 900, height: 600 } }); const bad = [], logs = [];
  pg.on('pageerror', (e) => bad.push('page error: ' + e.message)); pg.on('console', (m) => logs.push(m.text()));
  const late = (type) => logs.filter((l) => l.includes(`update late: «${type}»`)).length;
  // (the next frame is held back by a busy page, as the window of the view hidden behind the splash screen holds it back
  // at the start)
  try {
    await pg.goto(`http://localhost:${port}/viewer.html?test=1`);
    await pg.waitForFunction(() => window.__dbg, null, { timeout: 60000 });
    await pg.evaluate((p) => { window.__dbg.onMessage({ type: 'init', engine: `http://localhost:${p}/eng/` });
      const t = performance.now(); while (performance.now() - t < 2500) { /* busy */ } }, port);
    await pg.waitForTimeout(1200);
    if (late('init')) bad.push('at the start, before the first scene, «init» is written as late');
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'load', url: '/fixtures/floor_cube.glb' }));
    await pg.waitForFunction(() => window.__dbg.byId.size > 0, null, { timeout: 60000 });
    await pg.waitForTimeout(800);
    await pg.evaluate(() => { window.__dbg.onMessage({ type: 'boxes', on: false });
      const t = performance.now(); while (performance.now() - t < 2500) { /* busy */ } });
    await pg.waitForTimeout(1200);
    if (!late('boxes')) bad.push('after the first scene a message drawn late is no longer written');
  } catch (e) { bad.push('error ' + e.message); }
  console.log(bad.length ? 'STARTLATE_FAIL: ' + bad.join('; ') : 'STARTLATE_OK: at the start nothing is written as late; after the first scene a late picture still is');
  await b.close(); srv.close();
});
