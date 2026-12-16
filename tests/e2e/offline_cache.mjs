// Local-only test for returning visitors and the offline shell.
import assert from 'node:assert/strict';
import { chromium } from 'playwright';

const url = new URL('docs/sky-signal.html', process.env.SIM_URL || 'http://127.0.0.1:8123/');
assert.ok(['127.0.0.1', 'localhost'].includes(url.hostname), 'Use a local test origin');
const browser = await chromium.launch();
try {
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto(url.href);
  const result = await page.evaluate(async () => {
    await caches.open('unrelated-project');
    await caches.open('sdacs-v2-2026-06-04');
    await navigator.serviceWorker.register('sdacs-sw.js');
    await navigator.serviceWorker.ready;
    if (!navigator.serviceWorker.controller) {
      await new Promise(resolve => navigator.serviceWorker.addEventListener('controllerchange', resolve, { once: true }));
    }
    const names = await caches.keys();
    const name = names.find(k => k.startsWith('sdacs-'));
    if (name) {
      const cache = await caches.open(name);
      await cache.put('sky-signal.html', new Response('OLD COPY'));
    }
    return { names, name };
  });
  assert.ok(result.names.includes('unrelated-project'), 'Do not purge other projects on the same host');
  assert.ok(!result.names.includes('sdacs-v2-2026-06-04'));
  assert(result.name);
  await page.reload();
  await page.locator('#schedule').waitFor({ state: 'attached' });
  await page.waitForFunction(async name => {
    const record = await (await caches.open(name)).match('sky-signal.html');
    return record && (await record.text()).includes('id="schedule"');
  }, result.name);
  await context.setOffline(true);
  await page.goto(url.href + '?plan=2&lang=ko', { waitUntil: 'domcontentloaded' });
  assert.equal(await page.locator('.status').getAttribute('data-signal'), 'green');
  assert.equal(await page.evaluate(async () => (await fetch('simulator.html')).ok), true);
  assert.equal(await page.evaluate(async () => (await fetch('vendor/three/three.module.js')).ok), true);
  console.log('PASS refreshed online, retained other cache, reloaded schedule and 3D assets offline.');
} finally {
  await browser.close();
}
