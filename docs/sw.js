const CACHE_NAME = "waw-shell-v3";
const SHELL_URLS = ["./", "./manifest.webmanifest", "./icon-192.png", "./icon-512.png"];
const SHELL_ASSETS = ["manifest.webmanifest", "icon-192.png", "icon-512.png"];

self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await Promise.all(SHELL_URLS.map(async path => {
      try {
        const response = await fetch(path, {cache: "reload"});
        if (response.ok) await cache.put(path, response);
      } catch (_) {}
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(key => key.startsWith("waw-shell-") && key !== CACHE_NAME)
      .map(key => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", event => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (url.pathname.endsWith("/news.json")) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      const canonical = new URL("./news.json", self.registration.scope).toString();
      try {
        const response = await fetch(request, {cache: "no-store"});
        if (response.ok) await cache.put(canonical, response.clone());
        return response;
      } catch (error) {
        const saved = await cache.match(canonical);
        if (saved) return saved;
        throw error;
      }
    })());
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      try {
        const response = await fetch(request, {cache: "no-store"});
        if (response.ok) await cache.put("./", response.clone());
        return response;
      } catch (error) {
        const saved = await cache.match("./");
        if (saved) return saved;
        throw error;
      }
    })());
    return;
  }

  if (SHELL_ASSETS.some(path => url.pathname.endsWith("/" + path))) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      const saved = await cache.match(request);
      const update = fetch(request).then(response => {
        if (response.ok) cache.put(request, response.clone());
        return response;
      }).catch(() => saved);
      return saved || update;
    })());
  }
});
