/* Check the actual library, octave-shifted stress cases and regenerated transcriptions. */
'use strict';
global.window=global;
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
for(const k of ['core','library','assets/pop','catalog','assets/jay','easybook','assets/world',
  'collections','assets/pop-timing','assets/world-timing','timing','audio','audio-review','octave-fit'])require('../'+k+'.js');
const W=Wind,dir=path.join(__dirname,'results','audio-retrieval');
const result={library:0,originalOutside:0,transported:0,transcribed:0,rawOutside:0,changed:0,postOutside:0};
function check(ns,highD,register=0){
  const {byPitch}=W.holes(highD);
  const input=register?ns.map(n=>({...n,m:n.m==null?null:n.m+register})):ns;
  const {pitches,changes}=W.octaveFit.plan(input,highD);
  const indices=input.flatMap((n,i)=>n.m!=null&&!n.hold&&!byPitch[n.m]?[i]:[]);
  assert.deepEqual(changes.map(n=>n.index),indices);
  assert.equal(input.length,pitches.length);
  input.forEach((n,i)=>{
    const m=pitches[i];
    if(n.m===null)return assert.equal(m,null);
    assert.ok(byPitch[m]?.length);
    assert.equal(Math.abs(n.m-m)%12,0);
    if(byPitch[n.m])assert.equal(n.m,m);
    if(n.hold)assert.equal(m,pitches[i-1]);
  });
  return {changes,pitches};
}
for(const s of W.library){
  const ns=W.parse(s.src,s.root,s.meter);
  if(check(ns,false).changes.length)result.originalOutside++;
  result.library++;
  for(const offset of [-24,12,24]){
    check(ns,offset===12,offset);result.transported++;
  }
}
if(fs.existsSync(dir)){
  for(const file of fs.readdirSync(dir).filter(f=>f.endsWith('.json'))){
    const r=JSON.parse(fs.readFileSync(path.join(dir,file)));
    const notes=r.heard.map((n,i)=>({m:n.m,start:n.time,end:(r.heard[i+1]?.time??(n.time+.38))-.012}));
    const a=W.audio.quantize(notes,r.bpm,'4/4',4);
    const ns=W.parse(a.text);
    const {changes,pitches}=check(ns,false);
    result.transcribed++;
    if(changes.length){result.rawOutside++;result.changed+=changes.length;}
    const revised=ns.map((n,i)=>({...n,m:pitches[i],degree:W.degree(pitches[i],60)}));
    const b=W.audio.quantize(notes,r.bpm*.9,'3/4',3);
    const kept=W.audioReview.revoice(notes,revised,a.ranges,b,'3/4',60);
    assert.ok(kept,file);
    const updated=W.parse(kept.text,60,'3/4');
    const heads=ns=>ns.filter(n=>n.m!=null&&!n.hold).map(n=>n.m);
    assert.deepEqual(heads(updated),heads(revised),file);
    if(check(updated,false).changes.length)result.postOutside++;
  }
}
console.log(result);
assert.equal(result.postOutside,0);
assert.equal(result.originalOutside,0);
if(process.argv.includes('recordings'))assert.equal(result.transcribed,38);
