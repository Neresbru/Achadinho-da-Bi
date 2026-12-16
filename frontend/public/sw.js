self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (event) => {
  if (event.request.mode === "navigate")
    event.respondWith(
      fetch(event.request).catch(
        () =>
          new Response("Sem conexão. Reconecte para acessar o Achadinho da Bi.", {
            headers: { "Content-Type": "text/plain;charset=utf-8" },
          }),
      ),
    );
});
