const CACHE_NAME = 'kingsalon-v1';
const STATIC_ASSETS = [
  '/',
  '/static/images/1_haircut.png',
  '/static/images/2_detan.png',
  '/static/images/3_hair_coloring.png',
  '/static/images/4_facial_scrub.png',
  '/static/images/5_facial_massage.png',
  '/static/images/6_hairwash.png',
  '/static/images/7_hair_styling.png',
  '/static/images/background-image.png',
];

// Install: cache static assets
self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(STATIC_ASSETS))
  );
  self.skipWaiting();
});

// Activate: clean up old caches
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k)))
    )
  );
  self.clients.claim();
});

// Fetch: network first, fall back to cache
self.addEventListener('fetch', event => {
  // Don't cache POST requests (email/booking)
  if (event.request.method !== 'GET') return;

  event.respondWith(
    fetch(event.request)
      .then(response => {
        // Cache fresh responses
        const clone = response.clone();
        caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone));
        return response;
      })
      .catch(() => caches.match(event.request))
  );
});
