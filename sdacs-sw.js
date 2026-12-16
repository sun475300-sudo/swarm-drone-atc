// SDACS static shell. Never serve dashboard/API responses from a simulation cache.
const SCOPE = new URL(self.registration.scope);
const PREFIX = 'sdacs-static-' + SCOPE.pathname + '-';
const CACHE = PREFIX + 'v3';
const PRECACHE = [
  'swarm_3d_simulator.html',
  'manifest.webmanifest',
  'vendor/three/three.module.js',
  'vendor/three/addons/controls/OrbitControls.js',
];
// The repository root, standalone build and Pages share this worker. Some assets
// only exist in one of them, so missing optional files must not cancel installation.
const OPTIONAL = ['index.html', 'simulator.html', 'sky-signal.html', 'maritime_detection_simulator.html'];
const ASSETS = new Set([...PRECACHE, ...OPTIONAL]);

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await Promise.allSettled([...ASSETS].map(name =>
      cache.add(new Request(new URL(name, SCOPE), { cache: 'reload' }))
    ));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    const obsolete = keys.filter(key =>
      key === 'sdacs-v2-2026-06-04' || (key.startsWith(PREFIX) && key !== CACHE)
    );
    await Promise.all(obsolete.map(key => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET' || request.headers.has('range')) return;
  const url = new URL(request.url);
  if (url.origin !== SCOPE.origin || !url.pathname.startsWith(SCOPE.pathname)) return;
  const name = url.pathname.slice(SCOPE.pathname.length) || 'index.html';
  if (!ASSETS.has(name)) return;

  // Revalidate on every online visit. Language, schedule and bridge options
  // live in the browser URL; the static file is identical for every query.
  const key = new URL(name, SCOPE).href;
  event.respondWith((async () => {
    let response;
    try {
      response = await fetch(request, { cache: 'no-cache' });
    } catch {
      const cached = await caches.match(key, { cacheName: CACHE });
      return cached || new Response('Offline', { status: 503 });
    }
    if (response.status === 200 && !response.redirected) {
      const copy = response.clone();
      event.waitUntil(caches.open(CACHE).then(cache => cache.put(key, copy)).catch(() => {}));
    }
    return response;
  })());
});
