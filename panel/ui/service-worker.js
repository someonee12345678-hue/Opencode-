"use strict";

const CACHE = "panel-offline-v5";
const ASSETS = ["/", "/theme.css", "/app.js", "/offline.js", "/slips.js", "/slips.css"];
const DATA = new Set(["/v1/nodes", "/v1/queue", "/v1/approvals", "/v1/usage",
  "/v1/logs", "/v1/morning-report", "/v1/lanes", "/v1/stalled"]);

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(ASSETS)));
});

self.addEventListener("activate", event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(
    keys.filter(key => key.startsWith("panel-offline-") && key !== CACHE)
      .map(key => caches.delete(key)))));
});

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin ||
      (!ASSETS.includes(url.pathname) && !DATA.has(url.pathname))) return;
  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    try {
      const response = await fetch(request);
      if (response.ok) await cache.put(request, response.clone());
      return response;
    } catch (error) {
      const cached = await cache.match(request);
      if (!cached) throw error;
      const headers = new Headers(cached.headers);
      headers.set("X-Panel-Offline", "1");
      return new Response(cached.body, {status: cached.status,
        statusText: cached.statusText, headers});
    }
  })());
});
