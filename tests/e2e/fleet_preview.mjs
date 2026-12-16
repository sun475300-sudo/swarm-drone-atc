// Exercise the exact pure selector embedded in the standalone simulator without a GPU.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { performance } from 'node:perf_hooks';

const source = fs.readFileSync(new URL('../../swarm_3d_simulator.html', import.meta.url), 'utf8');
const start = source.indexOf('const FLEET_LIMIT = ');
const end = source.indexOf('function updateFleetList()', start);
assert(start > 0 && end > start);
const preview = vm.runInNewContext(source.slice(start, end) + '\nfleetPreview;', {});
const order = ['EVADING', 'FAILED', 'HOLDING', 'RTL', 'LANDING', 'TAKEOFF', 'ENROUTE', 'GROUNDED'];
const rank = Object.fromEntries(order.map((p, i) => [p, i]));
const sorted = fleet => [...fleet].sort((a, b) => (rank[a.phase] ?? 9) - (rank[b.phase] ?? 9)).slice(0, 30);
function verify(fleet) {
  const original = [...fleet];
  assert.deepEqual(Array.from(preview(fleet)), sorted(fleet));
  assert.deepEqual(fleet, original);
}
for (const size of [0, 1, 29, 30, 31, 120, 500, 10000]) {
  const phases = [...order, 'UNKNOWN'];
  verify(Array.from({ length: size }, (_, id) => ({ id, phase: phases[(id * 7) % phases.length] })));
}
const fleet = Array.from({ length: 10000 }, (_, id) => ({
  id, phase: id === 9999 ? 'EVADING' : id % 17 === 0 ? 'HOLDING' : id % 5 === 0 ? 'TAKEOFF' : 'ENROUTE',
}));
verify(fleet);
assert.equal(preview(fleet)[0].id, 9999);
console.log('PASS fleet preview: 9 stable-order checks including unknown phases and a final urgent entry.');

// Timings are diagnostic. CI checks output equivalence, with no wall-clock threshold.
if (process.argv.includes('--benchmark')) {
  const sample = fn => {
    const t = performance.now();
    for (let i = 0; i < 20; i++) fn(fleet);
    return (performance.now() - t) / 20;
  };
  const times = [[], []];
  for (let i = 0; i < 13; i++) {
    for (const j of i % 2 ? [1, 0] : [0, 1]) {
      const ms = sample(j === 0 ? sorted : preview);
      if (i > 1) times[j].push(ms);
    }
  }
  const [before, after] = times.map(values => values.sort((a, b) => a - b)[5]);
  console.log({ node: process.version, msFullSort: before, msPreview: after });
}
