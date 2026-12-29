/* Audit actual accompaniment intervals on the performance timeline, in beats.
   Run with "node tests/coverage.js" or "node tests/coverage.js baseline". */
'use strict';
global.window=global;
for(const lib of ['core','rhythm','library','assets/pop','catalog','assets/jay','easybook','assets/world','collections','assets/pop-timing','assets/world-timing','timing','assets/backing','assets/interludes','ensemble','playback']){
  require('../'+lib+'.js');
}
const W=Wind, assert=require('node:assert/strict');
const baseline=process.argv.includes('baseline');
const rows=[],brief={};
const limit=.001;
function gaps(events,end){
  let prev=0,holes=[];
  for(const e of events){
    if(e.beat>prev+limit)holes.push([prev,e.beat]);
    prev=Math.max(prev,e.beat+e.len);
  }
  if(end>prev+limit)holes.push([prev,end]);
  return holes;
}
function audit(s){
  const notes=W.arrange(W.parse(s.src,s.root,s.meter),0);
  const opts={song:s,root:s.root,meter:s.meter,pickup:!!s.pickup,repeat:s.repeat,bpm:s.bpm,gentle:s.id==='sky'};
  const plan=W.sound.timeline(notes,opts);
  if(W.rhythm){
    const profile=W.rhythm.analyze(notes,s.meter,s.bpm);
    assert.ok(profile.suggested>=30&&profile.suggested<=s.bpm);
    assert.equal(profile.issues.length,0,s.id);
  }
  for(const s of plan.sequence)if(s.n.m!==null){
    assert.ok(Number.isFinite(s.emphasis.db)&&s.emphasis.db>=-5.8&&s.emphasis.db<=4.5,s.i+" "+s.n.degree);
    if(s.continued)assert.equal(s.emphasis.name,'保持');
    if(s.n.measure===1&&opts.pickup&&!s.continued)assert.notEqual(s.emphasis.name,'强拍');
  }
  const part=W.ensemble.arrange(notes,opts,plan);
  let prev=-1;
  for(const e of part){
    assert.ok(Number.isFinite(e.beat+e.len+e.m+e.v)&&e.beat>=prev-limit&&e.beat>=-limit&&e.len>0&&e.beat+e.len<=plan.end+limit&&e.v>0&&e.m>20&&e.m<110,JSON.stringify([s.id,e,prev]));
    prev=e.beat;
  }
  const rests=gaps(plan.sequence.filter(e=>e.n.m!==null),plan.end).filter(([a,b])=>b-a>=1.999);
  const holes=gaps(part,plan.end);
  const piano=gaps(part.filter(e=>!e.voice),plan.end);
  const biggest=g=>g.reduce((val,[a,b])=>Math.max(val,b-a),0);
  const muted=rests.flatMap(([a,b])=>holes.map(([x,y])=>[Math.max(x,a),Math.min(y,b)]).filter(([x,y])=>y-x>=.499));
  const kind=W.pianoParts[s.id]?'midi':s.changes?'changes':s.category==='练习'?'exercise':'chart';
  const row={id:s.id,name:s.name,kind,events:part.length,first:part[0]?.beat??plan.end,largest:biggest(holes),pianoGap:biggest(piano),rests:rests.length,miss:muted.length,longestRest:biggest(rests),restHole:biggest(muted),location:muted.sort((a,b)=>b[1]-b[0]-a[1]+a[0])[0],issues:W.report(notes,s.meter).length};
  rows.push(row);
}
for(const s of W.library)audit(s);
for(const kind of ['all','midi','changes','chart','exercise']){
  const group=rows.filter(r=>kind==='all'||r.kind===kind);
  const total=k=>group.reduce((a,b)=>a+b[k],0);
  const max=k=>Math.max(...group.map(r=>r[k]));
  brief[kind]={songs:group.length,events:total('events'),late:group.filter(r=>r.first>.001).length,halfBeatGap:group.filter(r=>r.largest>.499).length,rests:total('rests'),quietRests:total('miss'),songsWithQuietRests:group.filter(r=>r.miss).length,maxSilentBeats:max('largest'),maxPianoGap:max('pianoGap'),irregular:total('issues')};
}
console.table(brief);
console.table([...rows.slice(0,6),...rows.slice().sort((a,b)=>b.restHole-a.restHole).filter(r=>r.miss).slice(0,5)]);
require('node:fs').writeFileSync(__dirname+'/results/'+(baseline?'before':'after')+'-coverage.json',JSON.stringify({brief,rows}));
if(!baseline){assert.equal(brief.all.late,0);assert.equal(brief.all.quietRests,0);assert.ok(brief.all.maxPianoGap<.51);assert.equal(brief.all.halfBeatGap,0)}
