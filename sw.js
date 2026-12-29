/* Keep each deployment scope isolated, including sibling GitHub Pages projects. */
'use strict';
const prefix='wind12:'+self.registration.scope+':';
const version='wave-d-1';
const cacheName=prefix+version;
const coreFiles=[
  'index.html','style.css','manifest.webmanifest',
  'core.js','octave-fit.js','rhythm.js','library.js','catalog.js','easybook.js',
  'collections.js','artist-credits.js','song-search.js','timing.js','tempo-review.js',
  'drafts.js','formats.js','recording-search.js','midi-catalog.js','finder.js',
  'art.js','vision.js','audio.js','audio-dynamics.js','audio-review.js','source-follow.js',
  'match-tempo.js','calibration.js','edition-session.js','score.js','row-follow.js',
  'picture.js','text-score.js','notation-export.js','export-panel.js','ensemble.js',
  'instruments.js','playback.js','melody-search.js','bounce.js','lesson.js','app.js','studio.js',
  'assets/mark.svg','assets/icon-192.png','assets/icon-512.png','assets/bravura.woff2',
  'assets/pop.js','assets/jay.js','assets/world.js','assets/editions.js','assets/pop-timing.js',
  'assets/world-timing.js','assets/tempo-notes.js','assets/abcjs.min.js'
];
const extraFiles=[
  'assets/jianpu-index.js','assets/cached-drafts.js','assets/recordings.js','assets/cached-tracks.js',
  'assets/backing.js','assets/interludes.js','assets/acoustic.js','assets/pitch-kit.js',
  'assets/piano.js','assets/reed.js','assets/tf.min.js','assets/pitch-model.bin','assets/pitch-model.json'
];
const urlFor=file=>new URL(file,self.registration.scope).href;
const coreSet=new Set(coreFiles.map(urlFor));
const local=new Set([...coreFiles,...extraFiles].map(urlFor));
async function warmExtra(cache){
  await Promise.allSettled(extraFiles.map(async file=>{
    const url=urlFor(file);
    if(await cache.match(url))return;
    const res=await fetch(new Request(url,{cache:'reload'}));
    if(res.ok)await cache.put(url,res);
  }));
}
self.addEventListener('install',event=>{
  event.waitUntil((async()=>{
    const cache=await caches.open(cacheName);
    // Core practice runtime installs atomically; large sample/index packs warm resiliently.
    await cache.addAll([...coreSet].map(url=>new Request(url,{cache:'reload'})));
    await warmExtra(cache);
  })());
});
self.addEventListener('activate',event=>{
  event.waitUntil((async()=>{
    const keys=await caches.keys();
    await Promise.all(keys.filter(k=>k.startsWith(prefix)&&k!==cacheName).map(k=>caches.delete(k)));
    await self.clients.claim();
    const cache=await caches.open(cacheName);
    warmExtra(cache).catch(()=>{});
  })());
});
self.addEventListener('fetch',event=>{
  const request=event.request;
  if(request.method!=='GET')return;
  const url=new URL(request.url);
  if(url.origin!==self.location.origin)return;
  url.search='';
  const key=url.href===self.registration.scope?urlFor('index.html'):url.href;
  if(!local.has(key))return;
  event.respondWith((async()=>{
    const cache=await caches.open(cacheName);
    const hit=await cache.match(key);
    if(hit)return hit;
    const res=await fetch(request);
    if(res.ok)cache.put(key,res.clone()).catch(()=>{});
    return res;
  })());
});
