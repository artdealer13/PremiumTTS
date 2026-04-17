const APP_CACHE = 'magnolia-app-v6';
const AUDIO_CACHE = 'magnolia-audio-v6';
const RUNTIME_CACHE = 'magnolia-runtime-v6';
const HISTORY_NETWORK_ONLY_PREFIXES = ['/api/history', '/partials/history', '/files'];

const APP_SHELL = [
  '/',
  '/offline.html',
  '/manifest.webmanifest',
  '/static/js/app.js?v=20260409-voicesfix1',
  '/static/js/highlight-player.js?v=20260219-polish1',
  '/static/js/modules/api.js',
  '/static/js/modules/notifications.js',
  '/static/js/modules/presets.js',
  '/static/js/modules/reader.js',
  '/static/js/modules/history.js',
  '/static/js/modules/synthesis.js',
  '/static/js/modules/shortcuts.js',
  '/static/js/modules/dragDrop.js',
  '/static/js/modules/quickActions.js',
  '/static/js/modules/settingsPersistence.js',
  '/static/js/modules/synthesisErrorRecovery.js',
  '/static/js/modules/resultCard.js',
  '/static/js/modules/preflight.js',
  '/static/js/modules/voicesUI.js',
  '/static/css/highlight-player.css?v=20260219-polish1',
  '/static/css/premium-main.css?v=20260219-polish1',
  '/static/css/ui-visual-tokens.css',
  '/static/css/magnolia-tokens.css',
  '/static/css/tailwind.min.css',
  '/static/css/tailwind.generated.css'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(APP_CACHE).then((cache) => cache.addAll(APP_SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => ![APP_CACHE, AUDIO_CACHE, RUNTIME_CACHE].includes(key))
          .map((key) => caches.delete(key))
      )
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;

  // Sprint S0.2: не трогаем chrome-extension://, moz-extension:// и пр.
  if (!request.url.startsWith('http')) return;

  if (request.method !== 'GET') return;

  const url = new URL(request.url);

  if (HISTORY_NETWORK_ONLY_PREFIXES.some((prefix) => url.pathname.startsWith(prefix))) {
    event.respondWith(
      fetch(request, { cache: 'no-store' })
        .then((response) => {
          if (request.url.startsWith('http')) {
            caches.open(RUNTIME_CACHE).then((cache) => cache.delete(request, { ignoreSearch: true }));
          }
          return response;
        })
        .catch(() => Response.error())
    );
    return;
  }

  if (url.pathname.startsWith('/audio/')) {
    event.respondWith(
      caches.open(AUDIO_CACHE).then(async (cache) => {
        const cached = await cache.match(request);
        if (cached) return cached;

        try {
          const response = await fetch(request);
          if (response && response.status === 200 && request.url.startsWith('http')) {
            cache.put(request, response.clone());
          }
          return response;
        } catch (error) {
          return cached || caches.match('/offline.html');
        }
      })
    );
    return;
  }

  if (url.origin !== self.location.origin) {
    event.respondWith(
      caches.open(RUNTIME_CACHE).then(async (cache) => {
        const cached = await cache.match(request);
        if (cached) return cached;
        try {
          const response = await fetch(request);
          if (
            response &&
            (response.status === 200 || response.type === 'opaque') &&
            request.url.startsWith('http')
          ) {
            cache.put(request, response.clone());
          }
          return response;
        } catch {
          return cached || Response.error();
        }
      })
    );
    return;
  }

  event.respondWith(
    fetch(request)
      .then((response) => {
        const responseClone = response.clone();
        if (request.url.startsWith('http')) {
          caches.open(RUNTIME_CACHE).then((cache) => cache.put(request, responseClone));
        }
        return response;
      })
      .catch(async () => {
        const cached = await caches.match(request, { ignoreSearch: true });
        if (cached) return cached;

        if (request.mode === 'navigate') {
          return caches.match('/offline.html');
        }

        return Response.error();
      })
  );
});
