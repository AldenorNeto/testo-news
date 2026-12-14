// Service worker: guarda a "casca" do app, recebe os avisos (push) e abre o episódio ao tocar neles.
// Dados do Supabase e os áudios (mp3) nunca passam por aqui: vão direto para a rede.
const CACHE = "testonews-v1";
// Biblioteca do CDN num cache à parte, que não é apagado a cada versão nova do app
// (a versão dela é fixa na URL).
const LIB = "testonews-lib";
const CASCA = ["./", "index.html", "manifest.json", "icons/icon-192.png", "icons/icon-512.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(CASCA)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((ks) => Promise.all(ks.filter((k) => k !== CACHE && k !== LIB).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

function guardar(req, res, nome = CACHE) {
  const copia = res.clone();
  caches.open(nome).then((c) => c.put(req, copia));
  return res;
}

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET" || req.headers.has("range")) return;
  const url = new URL(req.url);
  const mesmaOrigem = url.origin === self.location.origin;
  const cdn = url.hostname === "cdn.jsdelivr.net";
  if (!mesmaOrigem && !cdn) return; // Supabase e o resto: direto na rede
  if (mesmaOrigem && url.pathname.endsWith(".mp3")) return;

  if (cdn) {
    e.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => guardar(req, res, LIB))));
    return;
  }

  // Arquivos do app: rede primeiro, sem reaproveitar a cópia de 10 min do GitHub Pages;
  // o cache só serve de reserva sem internet. Não guarda URLs com query (?code= do login).
  e.respondWith(
    fetch(req, { cache: "no-cache" })
      .then((res) => (url.search || !res.ok ? res : guardar(req, res)))
      .catch(() => caches.match(req).then((hit) => hit || caches.match("index.html")))
  );
});

self.addEventListener("push", (e) => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch { d = { corpo: e.data && e.data.text() }; }
  e.waitUntil(self.registration.showNotification(d.titulo || "testoNews", {
    body: d.corpo || "O áudio de hoje saiu.",
    icon: "icons/icon-192.png",
    badge: "icons/icon-192.png",
    tag: "episodio-do-dia",
    renotify: true,
    data: { tocar: d.tocar || "1" },
  }));
});

self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const tocar = (e.notification.data && e.notification.data.tocar) || "1";
  e.waitUntil((async () => {
    const abertas = await clients.matchAll({ type: "window", includeUncontrolled: true });
    const aberta = abertas.find((c) => c.url.startsWith(self.registration.scope));
    if (aberta) {
      await aberta.focus();
      aberta.postMessage({ tocar });
    } else {
      await clients.openWindow("./?tocar=" + encodeURIComponent(tocar));
    }
  })());
});
