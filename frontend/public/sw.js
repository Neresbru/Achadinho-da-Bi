// Versioned from the built HTML by the build script.
const release = "__HUB_RELEASE__";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) =>
  event.waitUntil(
    (async () => {
      for (const key of await caches.keys())
        if (/^(achadinho|ofertahub|hub-)/i.test(key)) await caches.delete(key);
      await self.clients.claim();
    })(),
  ),
);
self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.mode === "navigate")
    event.respondWith(
      fetch(req, { cache: "no-store" }).catch(
        () =>
          new Response(
            "Sem conexão. Reconecte para acessar o Achadinho da Bi.",
            {
              status: 503,
              headers: {
                "Content-Type": "text/plain;charset=utf-8",
                "Cache-Control": "no-store",
              },
            },
          ),
      ),
    );
});
