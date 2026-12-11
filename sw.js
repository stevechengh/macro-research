/* Scoped PWA, network first, last viewed data clearly marked offline. */
const PREFIX='macro-v15-'+self.registration.scope+'-',CACHE=PREFIX+'16.0-rc1';
const path=(p)=>new URL(p,self.registration.scope).href;
self.addEventListener('install',e=>e.waitUntil((async()=>{let c=await caches.open(CACHE);await c.addAll(['index.html','manifest.webmanifest','icon-192.png','icon-512.png','apple-touch-icon.png'].map(path));await self.skipWaiting()})()));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(let k of await caches.keys())if(k.startsWith(PREFIX)&&k!==CACHE)await caches.delete(k);await self.clients.claim()})()));
self.addEventListener('fetch',e=>{let r=e.request,u=new URL(r.url);if(r.method!=='GET'||!u.href.startsWith(self.registration.scope))return;
const data=u.pathname.startsWith(new URL('data/',self.registration.scope).pathname)&&u.pathname.endsWith('.json');
if(['research_report.md','research_evidence.csv','verification_bundle.zip'].some(p=>u.pathname===new URL(p,self.registration.scope).pathname))return;
if(!data&&r.mode!=='navigate')return;
e.respondWith((async()=>{let c=await caches.open(CACHE);try{let res=await fetch(r,data?{cache:"no-store"}:{});if(data){if(res.ok)await c.put(r,res.clone());else await c.delete(r)}else if(res.ok&&![path('research_report.html'),path('release_acceptance.html')].some(p=>u.pathname===new URL(p).pathname)&&res.headers.get('content-type')?.includes('text/html'))await c.put(path('index.html'),res.clone());return res}catch(err){if(!data)return [path('research_report.html'),path('release_acceptance.html')].some(p=>u.pathname===new URL(p).pathname)?Response.error():await c.match(path('index.html'))||Response.error();let old=await c.match(r);if(!old)return new Response(JSON.stringify({state:'failed',error:'離線，尚無快取'}),{headers:{'Content-Type':'application/json','X-Macro-Offline':'1'}});let headers=new Headers(old.headers);headers.set('X-Macro-Offline','1');return new Response(await old.blob(),{status:200,headers})}})());});
