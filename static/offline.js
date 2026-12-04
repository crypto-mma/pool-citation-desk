// All cache keys and requests are scoped to this deployment's path.
const group = "pool-desk:" + self.registration.scope + ":";
const version = group + CACHE;
const paths = new Set(ASSETS.map(p => new URL(p.slice(1), self.registration.scope).href));
self.addEventListener("install", event => event.waitUntil((async () => {
  const cache = await caches.open(version);
  await cache.addAll([...paths]);
  await self.skipWaiting();
})()));
self.addEventListener("activate", event => event.waitUntil((async () => {
  for (const key of await caches.keys()) {
    if (key.startsWith(group) && key !== version) await caches.delete(key);
  }
  await self.clients.claim();
})()));
self.addEventListener("fetch", event => {
  if (event.request.method === "GET" && paths.has(event.request.url)) {
    event.respondWith((async () => (await (await caches.open(version)).match(event.request)) || fetch(event.request))());
  }
});
