/* Silent comparison with the prior edition, including ties, chord changes,
   old resume locations and the first repeat after migrating a backup. */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
global.window=global;
for(const f of ['core','rhythm','library','assets/pop','catalog','assets/jay','easybook','assets/world',
    'collections','assets/pop-timing','assets/world-timing','timing','playback','ensemble','tempo-review'])
  require('../'+f+'.js');
const W=Wind,dir=path.join(__dirname,'results','before-meter');
function read(file,field){
  const source=fs.readFileSync(path.join(dir,file),'utf8');
  return JSON.parse(source.split('window.Wind.'+field+'=')[1].split(';\n')[0]);
}
const oldSongs=read('world.js','worldSongs'),oldTiming=read('world-timing.js','worldTiming');
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-6,a+' vs '+b);
const checks={'song-hey-jude':[27,48],'song-the-sounds-of-silence':[7,13,23,29,45,55]};
const out=[];
for(const [id,expected] of Object.entries(checks)){
  const orig=oldSongs.find(o=>o.id===id),s=W.library.find(o=>o.id===id);
  const parse=s=>W.arrange(W.parse(s.src,s.root,s.meter),0);
  const before=parse(orig),notes=parse(s);
  const opt={song:s,bpm:s.bpm,root:s.root,pickup:s.pickup,meter:s.meter};
  const plan=W.sound.timeline(notes,opt),clock=plan.clock,old=W.timing.fromPoints(oldTiming[id][2]);
  const band=W.ensemble.arrange(notes,opt,plan);
  const half=W.sound.timeline(notes,{...opt,bpm:.5*s.bpm});
  assert.equal(before.length,notes.length);
  assert.deepEqual(W.report(notes,s.meter),[]);
  assert.deepEqual(W.tempoReview.inspect(notes,s.meter,W.timing.record(s),s.pickup),[]);
  assert.deepEqual(W.parse(W.serialize(notes),s.root,s.meter),W.parse(s.src,s.root,s.meter));
  const changes=[];
  let attacks=0,worst=0;
  for(const [i,n] of notes.entries()){
    const o=before[i],cell=plan.sequence[i];
    for(const field of ['m','tie','hold','bar','measure'])assert.equal(o[field],n[field]);
    near(cell.time,old.at(o.beat));near(cell.time*2,half.sequence[i].time);
    near(clock.at(n.beat+n.len),old.at(o.beat+o.len));
    if(n.m!=null&&!n.hold){
      attacks++;
      worst=Math.max(worst,Math.abs((cell.playTime??cell.time)-old.at(o.beat)));
    }
    if(n.meter==='2/4'&&n.bar){
      const start=n.beat-n.local,end=n.beat+n.len;
      near(end-start,2);
      const inside=x=>x.beat>=start-1e-5&&x.beat<end-1e-5;
      const taps=plan.pulses.filter(inside),drums=band.filter(e=>inside(e)&&e.voice==='drums'&&[36,38].includes(e.m));
      assert.deepEqual(taps.map(p=>p.accent),[true,false]);
      assert.deepEqual(drums.map(p=>p.beat-start),[0,1]);
      near(taps[0].beat,start);near(taps[1].beat,start+1);
      assert.equal(notes[i+1].meterChange,'4/4');
      const a=notes.findIndex(p=>p.measure===n.measure),b=i;
      const loop=W.sound.timeline(notes,{...opt,a,b});
      near(loop.clock.total,clock.span(start,2));
      assert.equal(loop.pulses.length,2);
      const bpm=120/loop.clock.total;
      assert.ok(Math.abs(bpm/s.bpm-1)<.1);
      changes.push({bar:n.measure-1,bpm:+bpm.toFixed(2),clicks:taps.length,drums:drums.length});
    }
  }
  assert.equal(worst,0);
  assert.deepEqual(changes.map(x=>x.bar),expected);
  near(clock.total,old.total);
  assert.equal(s.changes.length,orig.changes.length);
  for(const [i,c] of s.changes.entries()){
    const prev=orig.changes[i];
    near(clock.at(c[0]),old.at(prev[0]));near(clock.at(c[0]+c[1]),old.at(prev[0]+prev[1]));
    assert.deepEqual(c.slice(2),prev.slice(2));
  }
  for(const useRegion of [true,false]){
    for(const a of [0,notes.findIndex(n=>n.meter),notes.findLastIndex(n=>n.meter),notes.length-5]){
      const b=Math.min(notes.length-1,a+28),start=before[a].beat,end=before[b].beat+before[b].len;
      const st={a,b,pos:(end-start)*.5,clips:[{name:'test',start,end}],bpm:orig.bpm*.75,tempoSet:true};
      if(useRegion)st.region={start,end};
      const data={sessions:{[id]:st}};
      W.upgradeCatalog(data);
      const saved=JSON.stringify(st);
      W.upgradeCatalog(data);assert.equal(JSON.stringify(st),saved);
      near(st.bpm,s.bpm*.75);near(st.clips[0].start,notes[a].beat);
      near(st.clips[0].end,notes[b].beat+notes[b].len);
      near(clock.at(notes[a].beat+st.pos),old.at((start+end)*.5));
      if(useRegion)near(st.region.start,notes[a].beat);
    }
  }
  out.push({name:s.name,attacks,maxAttackShiftSec:worst,chordChanges:s.changes.length,
    previousBpm:orig.bpm,bpm:s.bpm,seconds:clock.total,changes});
}
console.log(JSON.stringify(out));
fs.writeFileSync(path.join(__dirname,'results/meter-audit.json'),JSON.stringify(out,null,2));
