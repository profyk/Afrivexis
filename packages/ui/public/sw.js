// Public pages you have opened stay readable offline. Private pages are never stored.
const NAME = "afrivexis-12", PRIVATE = /^\/(account|portal|orgs|messages|admin|rfqs|welcome|auth|sign|reset|invite|people|assistant)|^\/credit\/(new|mine)|^\/(impact|investment)\/(mine|journey|skills|ideas|mentors)/;
self.addEventListener("install", (e) => e.waitUntil(caches.open(NAME).then((c) => c.addAll(["/offline.html", "/icon-192.png", "/brand/mark.webp", "/brand/mark-dark.webp", "/brand/icons.svg", "/brand/band.svg"])).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((k) => Promise.all(k.filter((n) => n !== NAME).map((n) => caches.delete(n)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return;
  if (u.pathname.startsWith("/_next/static/") || u.pathname.startsWith("/brand/")) {
    e.respondWith(caches.match(e.request).then((hit) => hit || fetch(e.request).then((r) => { if (r.ok) { const copy = r.clone(); caches.open(NAME).then((c) => c.put(e.request, copy)); } return r; })));
  } else if (e.request.mode === "navigate") {
    const open = !PRIVATE.test(u.pathname);
    e.respondWith(fetch(e.request).then((r) => {
      if (open && r.ok && !r.redirected) { const copy = r.clone(); caches.open(NAME).then(async (c) => { await c.put(e.request, copy); const pages = (await c.keys()).filter((k) => !k.url.includes("/_next/") && !k.url.includes("/brand/")); if (pages.length > 40) await c.delete(pages[3]); }); }
      return r;
    }).catch(async () => (open && await caches.match(e.request)) || caches.match("/offline.html")));
  }
});
