/* Keep each deployment scope isolated, including sibling GitHub Pages projects. */
'use strict';
const prefix='wind12:'+self.registration.scope+':';
const version='wave-d-1';
const cacheName=prefix+version;
const files=[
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
  'assets/world-timing.js','assets/tempo-notes.js','assets/abcjs.min.js','assets/jianpu-index.js',
  'assets/cached-drafts.js','assets/recordings.js','assets/cached-tracks.js','assets/backing.js',
  'assets/interludes.js','assets/acoustic.js','assets/pitch-kit.js','assets/piano.js',
  'assets/reed.js','assets/tf.min.js','assets/pitch-model.bin','assets/pitch-model.json'
];
const urlFor=file=>new URL(file,self.registration.scope).href;
const local=new Set(files.map(urlFor));
self.addEventListener('install',event=>{
  event.waitUntil(caches.open(cacheName).then(cache=>
    cache.addAll([...local].map(url=>new Request(url,{cache:'reload'})))));
});
self.addEventListener('activate',event=>{
  event.waitUntil((async()=>{
    const keys=await caches.keys();
    await Promise.all(keys.filter(k=>k.startsWith(prefix)&&k!==cacheName).map(k=>caches.delete(k)));
    await self.clients.claim();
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
  event.respondWith(caches.open(cacheName).then(cache=>cache.match(key)).then(hit=>hit||fetch(request)));
});
