/* Deterministic boundary cases supplied by Antigravity and integration cases
   for the actual source clocks, pickup numbering and uninterrupted passages. */
'use strict';
global.window=global;
const fs=require('node:fs'),assert=require('node:assert/strict');
for(const f of ['core','rhythm','library','assets/pop','catalog','assets/jay','easybook','assets/world','collections','assets/pop-timing','assets/world-timing','timing','tempo-review'])require('../'+f+'.js');
const {reviewTempo,inspect}=Wind.tempoReview;
(function testReviewTempo() {
const eq = (a, b, msg) => { if (a !== b) throw new Error(`${msg}: expected ${b}, got ${a}`); };
const near = (a, b, msg) => { if (Math.abs(a - b) > 1e-9) throw new Error(`${msg}: expected ~${b}, got ${a}`); };
const bar = (i, bpm, ext = {}) => {
const beats = ext.beats !== undefined ? ext.beats : 4;
return Object.freeze({
index: i * 8,
number: i + 1,
beats,
seconds: (beats * 60) / bpm,
full: true,
attacks: 4,
...ext,
});
};
const seq = (bpms) => Object.freeze(bpms.map((v, i) => bar(i, v)));

// 1. 孤立 1 小节精确达到 18% 边界，且不改写输入（Object.freeze 验证）
let res = reviewTempo(seq([100, 100, 100, 118, 100, 100, 100]));
eq(res.length, 1, 'exact 18% spike count');
eq(res[0].index, 24, 'spike index');
eq(res[0].number, 4, 'spike number');
near(res[0].bpm, 118, 'spike bpm');
near(res[0].nearby, 100, 'spike nearby');
near(res[0].ratio, 1.18, 'spike ratio');

// 2. 低于 18% 阈值不误报
eq(reviewTempo(seq([100, 100, 100, 117.9, 100, 100, 100])).length, 0, 'below 18%');

// 3. 孤立 2 小节连续异常只提示一次（含不等峰与等峰）
res = reviewTempo(seq([100, 100, 100, 122, 128, 100, 100, 100]));
eq(res.length, 1, '2-bar uneven spike once');
eq(res[0].number, 5, '2-bar uneven picks peak');
near(res[0].ratio, 1.28, '2-bar uneven ratio');

res = reviewTempo(seq([100, 100, 100, 125, 125, 100, 100, 100]));
eq(res.length, 1, '2-bar equal spike once');
eq(res[0].number, 4, '2-bar equal picks first');

// 4. 3 小节以上偏快、持续加速、渐快再渐慢均不误报
eq(reviewTempo(seq([100, 100, 100, 125, 125, 125, 100, 100, 100])).length, 0, '3-bar fast run');
eq(reviewTempo(seq([100, 108, 118, 130, 144, 160])).length, 0, 'accelerando');
eq(reviewTempo(seq([100, 100, 100, 112, 125, 112, 100, 100, 100])).length, 0, '3-bar gradual hump');

// 5. 切换到另一稳定速度（升速与降速）及首尾无恢复边界不误报
eq(reviewTempo(seq([100, 100, 100, 140, 140, 140, 140])).length, 0, 'step up');
eq(reviewTempo(seq([140, 140, 140, 140, 100, 100, 100])).length, 0, 'step down');
eq(reviewTempo(seq([130, 100, 100, 100])).length, 0, 'first bar fast');
eq(reviewTempo(seq([100, 100, 100, 130])).length, 0, 'last bar fast');

// 6. 弱起、纯间奏与无效值过滤，且不影响真实异常定位
const mixed = Object.freeze([
null,
bar(0, 160, { full: false, beats: 0.5 }), // 弱起
bar(1, 100),
bar(2, 100),
bar(3, 180, { attacks: 0 }),              // 纯间奏
bar(4, 100, { seconds: 0 }),              // 无效时长
bar(5, 100, { beats: NaN }),              // 无效拍数
bar(6, 125),                              // 真实异常
bar(7, 100),
bar(8, 100),
]);
res = reviewTempo(mixed);
eq(res.length, 1, 'mixed valid spike count');
eq(res[0].number, 7, 'mixed spike bar number');
near(res[0].ratio, 1.25, 'mixed spike ratio');
eq(reviewTempo(null).length, 0, 'non-array input');
eq(reviewTempo([]).length, 0, 'empty input');

// 7. 换拍号（含小数拍数）与摇摆/轻度弹性速度不误报
const metersAndSwing = Object.freeze([
bar(0, 100, { beats: 4 }),
bar(1, 103, { beats: 3 }),
bar(2, 97,  { beats: 2.5 }),
bar(3, 102, { beats: 3.5 }),
bar(4, 98,  { beats: 2 }),
bar(5, 101, { beats: 4 }),
]);
eq(reviewTempo(metersAndSwing).length, 0, 'meter change & swing');

// 8. 长谱线性扫描与结果顺序验证（5000 小节）
const longBars = Array.from({ length: 5000 }, (_, i) =>
bar(i, i === 1000 ? 120 : (i === 3500 || i === 3501 ? 130 : 100))
);
res = reviewTempo(longBars);
eq(res.length, 2, 'long score alert count');
eq(res[0].number, 1001, 'long score 1st alert');
eq(res[1].number, 3501, 'long score 2nd alert');

console.log('reviewTempo: all tests passed');
})();
function testBars(notes,times,pickup=false){
  const ns=Wind.parse(notes,60,'4/4'),pts=[[0,0]];
  let t=0;
  ns.filter(n=>n.bar).forEach((n,j)=>pts.push([n.beat+n.len,t+=times[j]]));
  // Durations are differences of cumulative timestamps. Ignore only roundoff
  // in this comparison, keeping the detector's threshold tests at full precision.
  const clean=x=>Number(x.toFixed(9));
  return inspect(ns,'4/4',[100,'midi',pts],pickup).map(({index,number,bpm,nearby,ratio})=>
    ({index,number,bpm:clean(bpm),nearby:clean(nearby),ratio:clean(ratio)}));
}
const normal='1:4 | ';
assert.deepEqual(testBars(normal+'0:4 | '+normal.repeat(2),[2,2,1,2]),[]);
assert.deepEqual(testBars('1:4~ | 1:4 | '+normal.repeat(2),[2,2,1,2]),[]);
assert.deepEqual(testBars(normal+'1:3 | '+normal.repeat(2),[2,1.5,1,2]),[]);
assert.deepEqual(testBars('1 | '+normal.repeat(2),[.5,1,2],true),[]);
assert.deepEqual(testBars('1 | '+normal.repeat(3),[.5,2,1,2],true),[{number:2,index:2,bpm:240,nearby:120,ratio:2}]);

// Explicit meter changes: same-length distinct meters, in-section spikes, restore default, and boundary guards.
const b3='1:3 | ',b4='1:4 | ';
// Same beat length (3 beats) across [3/4] -> [6/8]: must not bridge across meter change.
assert.deepEqual(testBars('[3/4] '+b3+b3+b3+'[6/8] '+b3.repeat(3),[1.8,1.8,1.8*100/130,1.8,1.8,1.8]),[]);
// Same beat length (4 beats) across 4/4 -> [2/2]: must not bridge across meter change.
assert.deepEqual(testBars(b4.repeat(3)+'[2/2] '+b4.repeat(3),[2.4,2.4,2.4*100/130,2.4,2.4,2.4]),[]);
// Genuine spike inside a continuous [3/4] section (bars 3..7, spike at bar 5).
assert.deepEqual(
  testBars(b4.repeat(2)+'[3/4] '+b3.repeat(5),[2.4,2.4,1.8,1.8,1.44,1.8,1.8]),
  [{number:5,index:4,bpm:125,nearby:100,ratio:1.25}]
);
// Genuine spike inside a continuous [6/8] section.
assert.deepEqual(
  testBars('[6/8] '+b3.repeat(5),[1.8,1.8,1.44,1.8,1.8]),
  [{number:3,index:2,bpm:125,nearby:100,ratio:1.25}]
);
// Restore default 4/4 after [3/4]: detects spike in restored 4/4 without bridging [3/4].
assert.deepEqual(
  testBars('[3/4] '+b3.repeat(3)+'[4/4] '+b4.repeat(5),[1.8,1.8,1.8,2.4,2.4,1.92,2.4,2.4]),
  [{number:6,index:5,bpm:125,nearby:100,ratio:1.25}]
);
assert.deepEqual(
  testBars('[3/4] '+b3.repeat(3)+'[4/4] '+b4.repeat(3),[1.8,1.8,1.8*100/130,2.4,2.4,2.4]),
  []
);
// Pickup, rest, tied-through bar, and incomplete bar inside [3/4] must split segments.
assert.deepEqual(testBars('1 | [3/4] '+b3+'0:3 | '+b3.repeat(2),[.5,1.8,1.8,1.44,1.8],true),[]);
assert.deepEqual(testBars('[3/4] '+b3+'1:3~ | 1:3 | '+b3.repeat(2),[1.8,1.8,1.44,1.8,1.8]),[]);
assert.deepEqual(testBars('[3/4] '+b3+'1:2 | '+b3.repeat(2),[1.8,1.2,1.44,1.8]),[]);
assert.deepEqual(
  testBars('1 | [3/4] '+b3.repeat(5),[.5,1.8,1.8,1.44,1.8,1.8],true),
  [{number:3,index:3,bpm:125,nearby:100,ratio:1.25}]
);
const report={songs:0,variable:0,bars:0,locations:[]};
for(const s of Wind.library){
  const ns=Wind.parse(s.src,s.root,s.meter),data=Wind.timing.record(s);
  report.songs++;
  report.bars+=ns.at(-1).measure;
  if(data?.[2]?.length>2)report.variable++;
  for(const entry of inspect(ns,s.meter,data,s.pickup)){
    assert.equal(ns[entry.index].measure,entry.number+Number(!!s.pickup));
    assert.ok(entry.ratio>=1.18-1e-12);
    report.locations.push({id:s.id,name:s.name,source:data[1],...entry});
  }
}
console.log(JSON.stringify(report,null,2));
fs.writeFileSync(__dirname+'/results/tempo-review.json',JSON.stringify(report,null,2));
assert.deepEqual(report.locations,[],'Unexpected tempo spike in the built-in library');
