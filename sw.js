/* Scoped PWA, network first. Home and research cached separately; decision is hidden on offline/mixed snapshot. */
const PREFIX='macro-v15-'+self.registration.scope+'-',CACHE=PREFIX+'16.1g-cycle-ui';
const path=p=>new URL(p,self.registration.scope).href;
self.addEventListener('install',e=>e.waitUntil((async()=>{let c=await caches.open(CACHE);await c.addAll(['index.html','research.html','manifest.webmanifest','icon-192.png','icon-512.png','apple-touch-icon.png'].map(path));await self.skipWaiting()})()));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(let k of await caches.keys())if(k.startsWith(PREFIX)&&k!==CACHE)await caches.delete(k);await self.clients.claim()})()));
self.addEventListener('fetch',e=>{let r=e.request,u=new URL(r.url);if(r.method!=='GET'||!u.href.startsWith(self.registration.scope))return;
const data=u.pathname.startsWith(new URL('data/',self.registration.scope).pathname)&&u.pathname.endsWith('.json');
if(['research_report.md','research_evidence.csv','verification_bundle.zip'].some(p=>u.pathname===new URL(p,self.registration.scope).pathname))return;
if(!data&&r.mode!=='navigate')return;
const nav=u.pathname===new URL('research.html',self.registration.scope).pathname?path('research.html'):[new URL('.',self.registration.scope).pathname,new URL('index.html',self.registration.scope).pathname].includes(u.pathname)?path('index.html'):null;
e.respondWith((async()=>{let c=await caches.open(CACHE);try{let res=await fetch(r,{cache:'no-store'});if(data){if(res.ok)await c.put(r,res.clone());else await c.delete(r)}else if(nav&&res.ok&&res.headers.get('content-type')?.includes('text/html'))await c.put(nav,res.clone());return res}catch(err){if(!data)return nav?await c.match(nav)||Response.error():Response.error();let old=await c.match(r);if(!old)return new Response(JSON.stringify({state:'failed',error:'離線，尚無快取'}),{headers:{'Content-Type':'application/json','X-Macro-Offline':'1'}});let headers=new Headers(old.headers);headers.set('X-Macro-Offline','1');return new Response(await old.blob(),{status:200,headers})}})());});
