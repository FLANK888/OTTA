/* 離線保存。頁面以網路為先，語音檔以保存的為先；語音重新產生後，把 VER 加一 */
const VER='otta-1',CORE=['./','index.html','manifest.webmanifest','icon-192.png','icon-512.png'];
self.addEventListener('install',e=>e.waitUntil(caches.open(VER).then(c=>c.addAll(CORE)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('otta-')&&x!==VER).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url);
 if(e.request.method!=='GET'||u.origin!==location.origin)return;
 const keep=r=>{if(r.ok){const c=r.clone();e.waitUntil(caches.open(VER).then(x=>x.put(e.request,c)))}return r};
 e.respondWith(u.pathname.includes('/voice/')
  ?caches.match(e.request).then(r=>r||fetch(e.request).then(keep))
  :fetch(e.request).then(keep).catch(()=>caches.match(e.request,{ignoreSearch:true}).then(r=>r||(e.request.mode==='navigate'?caches.match('index.html'):Response.error()))));
});
