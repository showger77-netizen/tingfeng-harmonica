/* Silent diagnostic. No audio or note content saved. */
global.window=global;
global.document={hidden:false};
const fs=require('node:fs'),assert=require('node:assert/strict');
for(const k of ['core','library','assets/pop','catalog','assets/jay','easybook','assets/world','assets/editions',
    'collections','assets/pop-timing','assets/world-timing','timing','assets/interludes','calibration'])
    require('../'+k+'.js');
const old=process.argv.includes('old');
for(const k of ['rhythm','instruments','playback'])require((old?'./results/before-ag59/':'../')+k+'.js');
const W=Wind;
const totals={songs:0,attacks:0,offsetSongs:0,offsetAttacks:0,offsetErrors:0,worstMs:0,overlap:0,
  gaps:0,quietGaps:0,turns:0,repeated:0,accentJumps:0,links:0,microRest:0,legatoOver80:0};
const rows=[];
for(const s of W.library){
  const n=W.arrange(W.parse(s.src,s.root,s.meter),0);
  const timeline=(song,bpm)=>W.sound.timeline(n,{song,bpm,root:s.root,meter:s.meter,repeat:s.repeat,pickup:s.pickup});
  const a=timeline(s,s.bpm);
  const bpm=+(s.bpm*.84).toFixed(2);
  const adj=W.calibration.adjust(s,{bpm,matches:42,span:25}),b=timeline(adj,bpm);
  const row={id:s.id,...totals};
  for(const k of Object.keys(totals))row[k]=0;
  row.songs=1;
  if(!adj.calibration||!a.sequence.some(x=>x.playTime!=null))continue;
  row.offsetSongs=1;
  let last,art;
  for(const [i,x] of a.sequence.entries()){
    if(x.n.m===null||x.continued)continue;
    const y=b.sequence[i],rate=bpm/s.bpm;
    row.attacks++;
    const style=W.instruments.expression(a.sequence,i);
    const t=x.playTime??x.time,d=x.playSeconds??x.seconds;
    const error=1e3*Math.max(Math.abs((y.playTime??y.time)*rate-t),Math.abs((y.playSeconds??y.seconds)*rate-d));
    if(Math.abs(t-x.time)+Math.abs(d-x.seconds)>.0001)row.offsetAttacks++;
    if(error>.01)row.offsetErrors++;
    row.worstMs=Math.max(row.worstMs,error);
    if(last){
      const end=last.playTime+last.playSeconds,gap=t-end;
      assert(gap>=-.0001);
      if(gap>.003)row.gaps++;
      if(gap>.003&&gap<.055)row.microRest++;
      if(gap<.003&&art.exit==='open')row.quietGaps++;
      if(art.turnOut)row.turns++;
      if(art.exit==='tongue')row.repeated++;
      if(art.join){
        row.links++;
        const over=W.instruments.durationFor(last.playSeconds,art)-last.playSeconds;
        if(over>d*.25)row.overlap++;
        if(over>.08)row.legatoOver80++;
      }
      if(gap<.003&&Math.max(last.playSeconds,d)<.38&&Math.abs(20*Math.log10(style.strength/art.strength))>4)row.accentJumps++;
    }
    last=x;art=style;
  }
  for(const k of Object.keys(totals))totals[k]=k==='worstMs'?Math.max(totals[k],row[k]):totals[k]+row[k];
  rows.push(row);
}
console.log(totals,rows.find(x=>x.id==='pop-330'));
fs.writeFileSync(__dirname+'/results/breath-audit'+(old?'-before':'')+'.json',JSON.stringify({totals,rows},null,1));
if(!old){
  assert.equal(totals.offsetErrors,0);
  assert(totals.offsetSongs>200&&totals.offsetAttacks>20000);
  assert.equal(totals.overlap,0);
}
