// Offline Service Worker for Kasese / Rwenzori Arabica Pocket Book (v2)
// Caches all local Uganda coffee pages and Android PWA icons on first Chrome visit
// so the pocket book opens and saves with zero signal / zero airtime.
"use strict";

var CACHE_NAME = "kasese-arabica-v2";
var PRECACHE_URLS = [
  "./kasese.html",
  "./guide.html",
  "./guide.htm",
  "./index.html",
  "./manifest.webmanifest",
  "./icon.svg",
  "./icon-192.png",
  "./icon-512.png"
];

self.addEventListener("install", function (event) {
  event.waitUntil(
    caches.open(CACHE_NAME).then(function (cache) {
      return cache.addAll(PRECACHE_URLS);
    }).then(function () {
      return self.skipWaiting();
    })
  );
});

self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(
        keys.filter(function (k) { return k !== CACHE_NAME; })
            .map(function (k) { return caches.delete(k); })
      );
    }).then(function () {
      return self.clients.claim();
    })
  );
});

self.addEventListener("fetch", function (event) {
  if (event.request.method !== "GET") return;
  var url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;

  event.respondWith(
    caches.match(event.request).then(function (cached) {
      var networkFetch = fetch(event.request).then(function (resp) {
        if (resp && resp.ok && resp.type === "basic") {
          var copy = resp.clone();
          caches.open(CACHE_NAME).then(function (c) { c.put(event.request, copy); });
        }
        return resp;
      }).catch(function () {
        return null;
      });

      if (cached) {
        event.waitUntil(networkFetch);
        return cached;
      }
      return networkFetch.then(function (resp) {
        if (resp) return resp;
        if (event.request.mode === "navigate") {
          return caches.match("./kasese.html");
        }
        return new Response("Offline — open Kasese Coffee Pocket Book", {
          status: 503,
          headers: { "Content-Type": "text/plain; charset=utf-8" }
        });
      });
    })
  );
});
