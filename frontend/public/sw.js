// Service worker ARGUS-a: dzięki niemu telefon instaluje HUD jako aplikację i otwiera go także bez sieci
// (wtedy pokazuje stan „rozłączony”). Dane (/api, /ws) nigdy nie trafiają do pamięci podręcznej:
// to odpowiedzi o Twoich dokumentach, a przy tym zawsze muszą być aktualne.
const PAMIEC = 'argus-hud-v1'

self.addEventListener('install', () => self.skipWaiting())
self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((nazwy) => Promise.all(nazwy.filter((n) => n !== PAMIEC).map((n) => caches.delete(n))))
      .then(() => self.clients.claim()),
  )
})

function doPamieci(url) {
  return url.origin === self.location.origin
    && !url.pathname.startsWith('/api/')
    && !url.pathname.startsWith('/ws')
    && !url.search.includes('klucz=')
    && !url.pathname.endsWith('.crt')
}

// Najpierw sieć (zawsze najnowszy HUD), pamięć tylko gdy komputer z ARGUS-em jest nieosiągalny
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url)
  if (e.request.method !== 'GET' || !doPamieci(url)) return
  e.respondWith(
    fetch(e.request)
      .then((odp) => {
        if (odp.ok && odp.type === 'basic') {
          const kopia = odp.clone()
          void caches.open(PAMIEC).then((c) => c.put(e.request, kopia))
        }
        return odp
      })
      .catch(() => caches.match(e.request).then((z) => z ?? (e.request.mode === 'navigate' ? caches.match('/') : undefined))
        .then((z) => z ?? Response.error())),
  )
})
