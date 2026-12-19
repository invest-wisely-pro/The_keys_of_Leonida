/* Taccuino di Leonida — service worker: funziona anche senza rete dopo la prima apertura. */
const VERSION = 'leonida-2.50';
const FILES = ['./', 'index.html', 'data.json', 'manifest.webmanifest', 'img/map.jpg', 'img/art_beach.jpg', 'img/art_cal.jpg',
  'casseforti.json', 'extra.json', 'zone.json', 'img/art_dimez.jpg', 'img/art_raul.jpg', 'icons/icon-192.png', 'icons/icon-512.png', 'lib/leaflet.js', 'lib/leaflet.css', 'terra.png', 'trucchi.json'];
self.addEventListener('install', e => {
  // cache: 'reload' = scarica sempre i file nuovi dal sito, mai copie vecchie della memoria del telefono.
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(FILES.map(f => new Request(f, { cache: 'reload' })))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(k => Promise.all(k.filter(n => n.startsWith('leonida-') && n !== VERSION).map(n => caches.delete(n))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET') return;
  const u = new URL(r.url);
  // I luoghi, le casseforti a tastierino e i collezionabili: prima la rete (aggiornamento giornaliero), poi la copia salvata.
  const dati = u.origin === location.origin && (u.pathname.match(/\/(data|casseforti|extra|foto|modelli|auto|gioco)\.json$/) || [])[1];
  // Foto dei luoghi: dopo la prima volta restano sul telefono (si vedono anche senza rete).
  if (u.origin === location.origin && /\/(foto\/L\d+|auto\/[a-z0-9-]+|gioco\/[a-z0-9-]+)\.jpg$/.test(u.pathname)) {
    e.respondWith(caches.open('foto-leonida').then(c => c.match(r).then(m => m || fetch(r).then(res => { if (res.ok) c.put(r, res.clone()); return res; }))));
    return;
  }
  if (dati) {
    const f = dati + '.json';
    e.respondWith(fetch(r.url, { cache: 'no-store' }).then(res => { const c = res.clone(); if (res.ok) caches.open(VERSION).then(x => x.put(f, c)); return res; })
      .catch(() => caches.match(f)));
    return;
  }
  // La pagina: prima la rete (così arrivano gli aggiornamenti), poi la copia salvata.
  if (r.mode === 'navigate') {
    e.respondWith(fetch(r.url, { cache: 'no-store', credentials: 'same-origin' }).then(res => { const c = res.clone(); if (res.ok) caches.open(VERSION).then(x => x.put('index.html', c)); return res; })
      .catch(() => caches.match('index.html')));
    return;
  }
  // Immagini, icone e caratteri: prima la copia salvata.
  if (u.origin === location.origin || u.host.endsWith('gstatic.com') || u.host.endsWith('googleapis.com')) {
    e.respondWith(caches.match(r).then(hit => hit || fetch(r).then(res => {
      if (res.ok || res.type === 'opaque') { const c = res.clone(); caches.open(VERSION).then(x => x.put(r, c)); }
      return res;
    })));
  }
});
