// Shows notifications and makes Kitchen Table installable. It keeps no copies of pages or notes.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', () => {});
self.addEventListener('push', (e) => {
  const d = e.data ? e.data.json() : {};
  e.waitUntil(self.registration.showNotification(d.title || 'Kitchen Table', {body: d.body || '', tag: d.tag || undefined, icon: '/static/icon-192.png'}));
});
self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({type: 'window'}).then((w) => (w.length ? w[0].focus() : self.clients.openWindow('/#home'))));
});
