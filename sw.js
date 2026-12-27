// Service worker: the app works offline with the data you've already opened.
// The page itself is fetched fresh when online (so updates show up), with the cached copy as a fallback.
// Data files are served from the cache straight away and refreshed in the background.
const VERSION = "azmap-v5";
const SHELL = ["./", "index.html", "leaflet.js", "manifest.webmanifest", "icons/icon-192.png", "icons/icon-512.png"];
const CORE = ["ld", "cd", "co", "counties", "meta", "states", "cities", "tribal", "econ", "elections", "hearings", "localgov", "city_info", "council_meetings", "population", "city_trends", "city_economy", "news", "measures", "city_results", "turnout", "old_results", "crosswalk", "candidates", "calendar", "vote_centers"].map(n => `data/${n}.json`).concat(["data/officeholders.csv", "qrcode.js"]);   // these also let questions be answered offline

self.addEventListener("install", e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL).then(() => Promise.allSettled(CORE.map(u => c.add(u))))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION && k !== "azmap-pack").map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin || url.pathname.includes("/api/") || url.pathname.includes("/states/") || url.pathname.includes("/us/")) return;   // the other states' pages, and other sites (map tiles, fonts, geocoders) go straight to the network
  if (req.mode === "navigate" || url.pathname.endsWith("/index.html")) {
    e.respondWith(fetch(req).then(r => { const c = r.clone(); caches.open(VERSION).then(x => x.put("index.html", c)); return r; })
      .catch(() => caches.match("index.html", { ignoreSearch: true })));
    return;
  }
  if (url.pathname.includes("/data/")) {
    e.respondWith(caches.open(VERSION).then(async c => {
      const hit = await caches.match(req, { ignoreSearch: true });   // the main cache or an offline pack
      const net = fetch(req, { cache: "no-cache" }).then(r => {
        if (r.ok) {
          const tag = x => x && (x.headers.get("etag") || x.headers.get("last-modified"));
          if (hit && tag(hit) && tag(r) && tag(hit) !== tag(r)) tell({ type: "data-updated", file: url.pathname.split("/").pop() });
          const r2 = r.clone(); c.put(req, r.clone()); caches.open("azmap-pack").then(p => p.match(req, { ignoreSearch: true }).then(h => h && p.put(req, r2))).catch(() => {});   // keep an offline pack current
        }
        return r; }).catch(() => hit);
      return hit || net;
    }));
    return;
  }
  e.respondWith(caches.match(req, { ignoreSearch: true }).then(hit => hit || fetch(req).then(r => { if (r.ok) { const c = r.clone(); caches.open(VERSION).then(x => x.put(req, c)); } return r; })));
});
// tell open pages that a data file changed since it was cached, so they can offer a reload
const tell = msg => self.clients.matchAll({ type: "window" }).then(cs => cs.forEach(c => c.postMessage(msg)));
// weekly digest reminder for the installed app (Chrome and Edge periodic background sync)
self.addEventListener("periodicsync", e => {
  if (e.tag !== "weekly-digest") return;
  e.waitUntil(self.registration.showNotification("Arizona district map: this week", { body: "Hearings, election dates and changes at your saved places", icon: "icons/icon-192.png", tag: "weekly-digest", data: { url: "./?source=app#home" } }));
});
self.addEventListener("notificationclick", e => { e.notification.close(); e.waitUntil(self.clients.matchAll({ type: "window" }).then(cs => cs.length ? cs[0].focus() : self.clients.openWindow((e.notification.data || {}).url || "./"))); });
self.addEventListener("message", e => { if (e.data === "skipWaiting") self.skipWaiting(); });
