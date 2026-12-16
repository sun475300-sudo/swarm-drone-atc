// Run against scripts/serve.py. All WebSocket traffic stays in Playwright.
import assert from 'node:assert/strict';
import { chromium } from 'playwright';

const url = new URL(process.env.SIM_URL || 'http://127.0.0.1:8123/swarm_3d_simulator.html');
url.searchParams.set('live', '1');
url.searchParams.set('ws', 'ws://127.0.0.1:8765');
url.searchParams.set('federationPeer', 'ws://127.0.0.1:8766');
const browser = await chromium.launch({
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
});
try {
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  // Avoid fetching external fonts in this local-only smoke test.
  await page.route('https://**/*', route => route.abort());
  await page.clock.install();
  let socket, peer;
  await page.routeWebSocket(/^ws:\/\/127\.0\.0\.1:8765/, ws => { socket = ws; });
  await page.routeWebSocket(/^ws:\/\/127\.0\.0\.1:8766/, ws => { peer = ws; });
  await page.goto(url.href);
  await page.waitForFunction(() => window._sdacs?.wsConnected && window._sdacs.federationPeerConnected);
  const badge = page.locator('#ws-status');
  const fed = page.locator('#federation-status');
  const state = async () => page.evaluate(() => {
    const s = window._sdacs;
    return [s.liveMode, s.droneCount, s.wsFrames, s.simTime];
  });
  const selected = () => page.evaluate(() => {
    const d = window._sdacs.getSelected();
    return [d.id, d.wx, d.wy, d.wz, d.vx, d.vy, d.vz, d.phase, d.battery];
  });
  const waitFor = async status => page.waitForFunction(
    value => document.querySelector('#ws-status').dataset.state === value, status,
  );
  const send = (t, drones, target = socket, backend = 'cpu') => target.send(JSON.stringify({
    t, drones, backend, stats: { conflicts: 7, near_misses: 2, collisions: 0, advisories: 4 },
  }));
  assert.deepEqual(await state(), [false, 0, 0, 0]);
  assert.equal(await badge.getAttribute('data-state'), 'waiting');
  assert.equal(await fed.textContent(), 'FED PEER WAIT');
  assert.equal(await page.locator('#stat-atc').textContent(), '—');
  const a = { id: 'DR000', pos: [45, -120, 60], vel: [1, -2, 3], phase: 'ENROUTE', battery: 76 };
  const b = { ...a, id: 'DR002', pos: [-30, 180, 20], battery: 58 };
  send(10, [b], peer);
  await page.waitForFunction(() => window._sdacs.federationGhostCount === 1);
  assert.deepEqual(await page.evaluate(() => window._sdacs.federationGhosts[0].peerPosition), [-30, 20, 180]);
  send(10, [a, b]);
  await waitFor('live');
  assert.deepEqual(await state(), [true, 2, 1, 10]);
  assert.equal(await page.evaluate(() => window._sdacs.selectDrone('DR000')), 'DR000');
  assert.deepEqual(await selected(), ['DR000', 45, 60, -120, 1, 3, -2, 'ENROUTE', 76]);
  assert.equal(await page.evaluate(() => window._sdacs.stats.nearMisses), 2);
  assert(await page.locator('#btn-start').isDisabled());
  await page.evaluate(() => window._sdacs.startSim());
  assert.equal(await page.evaluate(() => window._sdacs.simRunning), false);

  // Reordering must preserve selection. Invalid frames cannot partially overwrite the last fix.
  send(10.5, [b, { ...a, battery: 75 }]);
  await page.waitForFunction(() => window._sdacs.wsFrames === 2);
  const valid = await selected();
  assert.equal(valid.at(-1), 75);
  socket.send('{');
  send(11, [a], socket, null);
  send(11, [a], socket, '');
  send(11, [{ ...a, battery: 2 }, { ...b, pos: [0, null, 0] }]);
  send(11, [a, a]);
  send(11, [{ ...a, id: '1invalid' }]);
  send(11, [{ ...a, phase: 'not-a-phase' }]);
  send(10, [a]);
  send(10.5, [b]);
  await page.clock.fastForward(5500);
  await waitFor('stale');
  assert.equal(await fed.textContent(), 'FED PEER STALE');
  assert.deepEqual(await state(), [false, 2, 2, 10.5]);
  assert.deepEqual(await selected(), valid);

  send(12, [b]);
  send(12, [a], peer);
  await waitFor('live');
  await page.waitForFunction(() => window._sdacs.federationPeerFrames === 2);
  assert.equal(await fed.textContent(), 'FED PEER 1');
  assert.deepEqual(await state(), [true, 1, 3, 12]);
  assert.equal(await page.evaluate(() => window._sdacs.getSelected()), null);
  await Promise.all([socket.close(), peer.close()]);
  await waitFor('offline');
  assert.deepEqual(await state(), [false, 1, 3, 12]);
  assert.equal(await page.evaluate(() => window._sdacs.wsConnected), false);
  await page.waitForFunction(() => !window._sdacs.federationPeerConnected);
  assert.equal(await fed.textContent(), 'FED PEER OFFLINE');
  assert.deepEqual(errors, []);
  console.log('Bridge states, IDs, axes, invalid frames, staleness and disconnect passed.');
} finally {
  await browser.close();
}
