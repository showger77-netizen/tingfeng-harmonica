/* Independent deterministic behavior tests from Antigravity. */
'use strict';
global.window=global;
require('../core.js');require('../rhythm.js');
const {lineContour}=Wind.rhythm;
(function testLineContour() {
const ok = (cond, msg) => { if (!cond) throw new Error('FAIL: ' + msg); };
const makeSeq = (specs) => {
let t = 0;
return Object.freeze(specs.map((sp) => {
if (sp === null) return null;
const dur = sp.dur !== undefined ? sp.dur : 2.0;
const gap = sp.gap !== undefined ? sp.gap : 0.25;
const start = t;
const end = t + dur;
t = end + gap;
return Object.freeze({
start, end,
count: sp.count !== undefined ? sp.count : 6,
high: sp.high !== undefined ? sp.high : sp.mean + 2,
mean: sp.mean,
last: sp.last !== undefined ? sp.last : sp.mean,
answer: !!sp.answer,
});
}));
};
const checkLimits = (arr, label) => {
for (let i = 0; i < arr.length; i++) {
ok(Number.isFinite(arr[i]), `${label} finite[${i}]`);
ok(Math.abs(arr[i]) <= 1.35, `${label} abs<=1.35 [${i}]=${arr[i]}`);
if (i > 0) ok(Math.abs(arr[i] - arr[i - 1]) <= 1.15, `${label} step<=1.15 [${i}]`);
}
};

// 1. 极短谱与无效输入不加效果
ok(lineContour(null).length === 0 && lineContour([]).length === 0, 'empty/null');
for (const len of [1, 2, 3]) {
const r = lineContour(makeSeq([60, 72, 60].slice(0, len).map((m) => ({ mean: m }))));
ok(r.length === len && r.every((v) => v === 0), `short score len=${len}`);
}

// 2. 静止均匀旋律（即便音符密度、时值变化）不产生假起伏
const flat = makeSeq([
{ mean: 64, count: 2, dur: 1.5 }, { mean: 64, count: 24, dur: 0.7 },
{ mean: 64, count: 5, dur: 2.5 }, { mean: 64, count: 18, dur: 0.9 },
{ mean: 64, count: 4, dur: 2.0 }, { mean: 64, count: 12, dur: 1.2 },
]);
ok(lineContour(flat).every((v) => v === 0), 'static melody stays 0');

// 3. 孤立高音与单句孤立跳高不当高潮
const isoHighNote = makeSeq([64, 64, 64, 64, 64, 64].map((m, i) => ({ mean: m, high: i === 2 ? 86 : 66 })));
ok(lineContour(isoHighNote).every((v) => v === 0), 'isolated high note ignored');

const isoJump = makeSeq([60, 60, 76, 60, 60, 60].map((m) => ({ mean: m })));
ok(lineContour(isoJump).every((v) => v === 0), 'isolated 1-phrase jump ignored');

const archWithDecoy = makeSeq([
{ mean: 60 },
{ mean: 62, high: 86, count: 28, dur: 0.6 }, // 孤立高音 + 密集短音诱饵
{ mean: 65 },
{ mean: 69, high: 71, count: 4, dur: 2.4 },  // 真实高潮
{ mean: 66 },
{ mean: 61 },
]);
let r = lineContour(archWithDecoy);
checkLimits(r, 'archWithDecoy');
ok(r[3] === Math.max(...r) && r[3] > r[1] + 0.3, 'true climax beats decoy');

// 4. 温和引向高潮、回落、零附近，且不额外压低 answer 句
const baseArch = makeSeq([60, 63, 66, 70, 65, 61].map((m) => ({ mean: m, answer: false })));
const ansArch  = makeSeq([60, 63, 66, 70, 65, 61].map((m, i) => ({ mean: m, answer: i % 2 === 1 })));
const rBase = lineContour(baseArch), rAns = lineContour(ansArch);
checkLimits(rBase, 'baseArch');
ok(rBase[0] < rBase[1] && rBase[1] < rBase[2] && rBase[2] < rBase[3], 'builds to climax');
ok(rBase[3] > rBase[4] && rBase[4] > rBase[5], 'tapers after climax');
const meanDb = rBase.reduce((a, b) => a + b, 0) / rBase.length;
ok(Math.abs(meanDb) < 0.05, 'centered near 0 dB');
ok(rBase.every((v, i) => v === rAns[i]), 'answer flag does not attenuate');

// 5. 按长休止与乐句走向分段，非固定周期
const twoRestSections = makeSeq([
{ mean: 64 }, { mean: 71 }, { mean: 69 }, { mean: 65 }, { mean: 61, gap: 2.4 }, // 5句，早高潮(1)
{ mean: 60 }, { mean: 62 }, { mean: 65 }, { mean: 68 }, { mean: 72 }, { mean: 63 }, // 6句，晚高潮(9)
]);
r = lineContour(twoRestSections);
checkLimits(r, 'twoRestSections');
ok(r[1] > r[0] && r[1] > r[4], 'section 1 early peak');
ok(r[9] > r[5] && r[9] > r[10], 'section 2 late peak');

const contourSplit = makeSeq([60, 64, 69, 65, 60, 62, 65, 68, 72, 69, 64, 60].map((m) => ({ mean: m, gap: 0.2 })));
r = lineContour(contourSplit);
checkLimits(r, 'contourSplit');
ok(r[2] > 0 && r[4] < 0 && r[8] > 0 && r[8] > r[11], 'contour-driven split without fixed period');

// 6. 极端跨度、含无效项容错、可重复性与长谱 O(n)
const extreme = makeSeq([
{ mean: 50 }, { mean: 62 }, { mean: 74 }, { mean: 86, gap: 2.5 },
null,
{ mean: 86 }, { mean: 70 }, { mean: 54 }, { mean: 48 },
]);
const e1 = lineContour(extreme), e2 = lineContour(extreme);
ok(e1.length === extreme.length, 'keeps length with invalid slot');
checkLimits(e1, 'extreme');
ok(e1.every((v, i) => v === e2[i]), 'deterministic');

const longSeq = makeSeq(Array.from({ length: 4000 }, (_, i) => ({
mean: 60 + Math.round(6 * Math.sin(i * 0.45)),
gap: i % 13 === 12 ? 1.8 : 0.2,
})));
checkLimits(lineContour(longSeq), 'long 4000 phrases');

console.log('lineContour: all tests passed');
})();
