const CACHE_NAME = "vaaninipun-shell-v2.1";
const CORE_ASSETS = ["/", "/index.html", "/manifest.webmanifest", "/vad-worklet.js"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(CORE_ASSETS)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);

  // Never cache live dynamic API calls other than immutable static pack assets
  if (url.pathname.startsWith("/v1/") && !url.pathname.startsWith("/v1/packs")) {
    return;
  }

  // SPA navigation fallback to /index.html when offline for any client-side route
  if (request.mode === "navigate") {
    event.respondWith(fetch(request).catch(() => caches.match("/index.html")));
    return;
  }

  if (url.pathname.startsWith("/v1/packs") || url.pathname.startsWith("/packs/") || url.origin === self.location.origin) {
    event.respondWith(
      fetch(request)
        .then((resp) => {
          if (resp && resp.status === 200) {
            const clone = resp.clone();
            caches.open(CACHE_NAME).then((c) => c.put(request, clone));
          }
          return resp;
        })
        .catch(() => caches.match(request))
    );
  }
});
