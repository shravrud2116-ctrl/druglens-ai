/* DrugLens AI service worker.
 *
 * Honest scope: this caches the install assets (icons, manifest) so the home
 * screen icon and shell load instantly. It deliberately does NOT cache the
 * Streamlit page, because every page is rendered by a live Python server and a
 * cached copy would show stale predictions. A fully offline PWA is therefore
 * not possible with Streamlit; see README.md for what does work.
 */

const CACHE = "druglens-shell-v1";
const ASSETS = [
  "/app/static/manifest.json",
  "/app/static/icon-192.png",
  "/app/static/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(ASSETS)).catch(() => undefined));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key))))
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (!ASSETS.some((asset) => url.pathname.endsWith(asset))) return;

  event.respondWith(
    caches.match(request).then((cached) => cached || fetch(request).catch(() => cached))
  );
});
