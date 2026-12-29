/* Independent deterministic cases for the standalone alignment engine. */
'use strict';
global.window=global;global.Wind={};
require('../match-tempo.js');
const {matchTempo}=Wind;
(function testMatchTempo() {
  const ok = (c, msg) => { if (!c) throw new Error('FAIL: ' + msg); };
  const near = (a, b, tol, msg) => ok(Math.abs(a - b) <= tol, `${msg}: got ${a}, want ${b}±${tol}`);
  const scale = [60, 62, 64, 65, 67, 69, 71, 72, 74, 76];
  const durs = [0.5, 0.5, 1, 0.5, 1.5, 1, 0.5, 0.5, 2, 1, 0.75, 0.25];
  const genScore = (len, seed = 1) => {
    const out = [];
    let b = 0, st = seed;
    for (let i = 0; i < len; i++) {
      st = (st * 1103515245 + 12345) & 0x7fffffff;
      out.push(Object.freeze({ beat: b, m: scale[st % scale.length] }));
      b += durs[(st >> 8) % durs.length];
    }
    return Object.freeze(out);
  };
  const render = (notes, bpm, { shift = 0, off = 0, jitter = 0 } = {}) => notes.map((n, i) => ({
    time: off + n.beat * (60 / bpm) + (jitter ? (((i * 37) % 11) - 5) * (jitter / 5) : 0),
    m: n.m + shift,
  }));

  // 正例 1：中段截取 + 前奏 + 移调(+5) + 错八度(±12) + 删音 + 插音 + 抖动(±20ms)
  const sc1 = genScore(200, 7);
  const sub = sc1.slice(80, 116);
  const spb1 = 60 / 132, trueOff = 4.8 - sub[0].beat * spb1;
  const intro = Array.from({ length: 12 }, (_, i) => ({ time: i * 0.36, m: 55 + ((i * 5) % 11) }));
  const body = render(sub, 132, { shift: 5, off: trueOff, jitter: 0.02 })
  .map((n, i) => ({ ...n, m: i === 5 || i === 18 ? n.m + 12 : i === 11 || i === 25 ? n.m - 12 : n.m }))
  .filter((_, i) => i !== 8 && i !== 19 && i !== 28);
  body.splice(12, 0, { time: (body[11].time + body[12].time) / 2, m: 73 });
  body.splice(22, 0, { time: (body[21].time + body[22].time) / 2, m: 61 });
  let r = matchTempo(sc1, [...intro, ...body]);
  ok(r !== null, 'pos1 matched');
  near(r.bpm, 132, 1.0, 'pos1 bpm');
  ok(r.shift === 5, `pos1 shift=${r.shift}`);
  near(r.offset, trueOff, 0.15, 'pos1 offset');
  ok(r.matches >= 28 && r.span > 8, 'pos1 matches/span');

  // 正例 2：极慢(42 BPM)与极快(216 BPM)，绝不倍增或减半
  const sc2 = genScore(24, 19);
  r = matchTempo(sc2, render(sc2, 42, { off: 1.2, jitter: 0.015 }));
  ok(r !== null, 'slow 42 matched'); near(r.bpm, 42, 0.5, 'no doubling 42');
  r = matchTempo(sc2, render(sc2, 216, { off: 0.5, jitter: 0.01 }));
  ok(r !== null, 'fast 216 matched'); near(r.bpm, 216, 1.2, 'no halving 216');

  // 正例 3：向下移调(-2 -> shift=10) + 曲内重复副歌不误判为矛盾
  const verse = genScore(18, 31), bridge = genScore(18, 97);
  const vLen = verse[verse.length - 1].beat + 2, bLen = bridge[bridge.length - 1].beat + 2;
  const song = [
    ...verse,
    ...bridge.map((n) => ({ beat: n.beat + vLen, m: n.m })),
    ...verse.map((n) => ({ beat: n.beat + vLen + bLen, m: n.m })),
  ];
  r = matchTempo(song, render(verse, 108, { shift: -2, off: 2.0 }));
  ok(r !== null && r.shift === 10, 'downshift & repeated chorus ok');
  near(r.bpm, 108, 0.5, 'repeated chorus bpm');

  // A complete key change can still be unambiguous in time. Do not infer
  // which key the user played, and decline retiming if the rates disagree.
  const mod = genScore(32, 53);
  const recording = render(mod, 105, {shift:2, off:1.2, jitter:.009});
  const twice = factor => mod.concat(mod.map(n => ({
    beat:mod.at(-1).beat + 4 + n.beat*factor, m:n.m+1
  })));
  r=matchTempo(twice(1),recording);
  ok(r && r.shift===null && r.possibleShifts.length===2 && [1,2].every(k=>r.possibleShifts.includes(k)), 'key ambiguity is disclosed');
  near(r.bpm,105,.08,'shared tempo through a modulation');
  ok(matchTempo(twice(1.02),recording)===null, 'reject competing tempo in different keys');
  ok(matchTempo(twice(.5),recording)===null, 'reject half-time modulation');
  ok(matchTempo(twice(1),recording.slice(0,14))===null,'short common motif is inconclusive');

  // 反例 1：同音重复与单调二音交替
  const repS = Array.from({ length: 20 }, (_, i) => ({ beat: i, m: 60 }));
  ok(matchTempo(repS, render(repS, 100)) === null, 'reject repeated note');
  const altS = Array.from({ length: 20 }, (_, i) => ({ beat: i, m: i % 2 ? 62 : 60 }));
  ok(matchTempo(altS, render(altS, 100)) === null, 'reject 2-pitch trill');

  // 反例 2：过短（音符过少 / 时长过短）
  const short5 = sc2.slice(0, 5);
  ok(matchTempo(sc2, render(short5, 120)) === null, 'reject <6 notes');
  const fastShort = Array.from({ length: 7 }, (_, i) => ({ beat: i * 0.25, m: scale[i] }));
  ok(matchTempo(fastShort, render(fastShort, 120)) === null, 'reject short beatSpan/span');

  // 反例 3：无关曲子
  ok(matchTempo(genScore(200, 11), render(genScore(40, 223), 115)) === null, 'reject unrelated');

  // 反例 4：相互矛盾候选（同一旋律在谱中以 1x 与 0.5x 拍值各出现一次 -> 120 vs 60 BPM 同分矛盾）
  const motif = genScore(16, 43), mid = genScore(16, 89);
  const mLen = motif[motif.length - 1].beat + 4, midLen = mid[mid.length - 1].beat + 4;
  const ambig = [
    ...motif,
    ...mid.map((n) => ({ beat: n.beat + mLen, m: n.m })),
    ...motif.map((n) => ({ beat: n.beat * 0.5 + mLen + midLen, m: n.m })),
  ];
  ok(matchTempo(ambig, render(motif, 120)) === null, 'reject contradictory 120 vs 60');

  // Two verses have a different tempo. Only the first one explains the
  // four-note ending. The shared portion by itself must still be rejected.
  const complete=genScore(33,321);
  const copy=complete.slice(0,-4).map(n=>({beat:complete.at(-1).beat+5+n.beat*.94,m:n.m}));
  const sameStart=complete.concat(copy);
  const performed=render(complete,60,{off:3.2,jitter:.004});
  ok(matchTempo(sameStart,performed.slice(0,-4))===null,'ambiguous before the ending');
  ok(matchTempo(sameStart,render(complete,76))===null,'under two seconds of additional evidence');
  const full=matchTempo(sameStart,performed);
  ok(full && full.first===0 && full.matches===33,'use the distinct final phrase');
  near(full.bpm,60,.1,'matched verse tempo');

  // 反例 5：超出 30-240 BPM 不擅自倍增减半
  ok(matchTempo(sc2, render(sc2, 24)) === null, 'reject <30 BPM');
  ok(matchTempo(sc2, render(sc2, 280)) === null, 'reject >240 BPM');

  // 性能与不可变检查：5000 谱面音符 + 600 录音起音
  const bigS = genScore(5000, 5), bigSub = bigS.slice(2500, 2900);
  const bigOff = 10 - bigSub[0].beat * (60 / 116);
  const bigA = Object.freeze([
    ...Array.from({ length: 100 }, (_, i) => Object.freeze({ time: i * 0.09, m: 48 + (i % 9) })),
    ...render(bigSub, 116, { shift: 7, off: bigOff, jitter: 0.015 }).map((x) => Object.freeze(x)),
    ...Array.from({ length: 100 }, (_, i) => Object.freeze({ time: 260 + i * 0.25, m: 52 + (i % 7) })),
  ]);
  r = matchTempo(bigS, bigA);
  ok(r !== null && r.shift === 7 && r.matches >= 350, '5000x600 scale matched');
  near(r.bpm, 116, 0.5, '5000x600 bpm');

  console.log('matchTempo: all tests passed');
})();
