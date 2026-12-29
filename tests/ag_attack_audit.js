/* Silent Node audit: early onsets (>5ms), go/play/seek, cross-tie late attacks, retime, and loop. */
'use strict';
global.window = global;
global.document = { hidden: false };
const assert = require('node:assert/strict');

for (const k of [
  'core', 'rhythm', 'library', 'assets/pop', 'catalog', 'assets/jay', 'easybook',
  'assets/world', 'assets/editions', 'collections', 'assets/pop-timing', 'assets/world-timing',
  'timing', 'playback'
]) {
  require('../' + k + '.js');
}

const W = Wind;
const log = [];
const gainParam = () => ({
  value: 1,
  cancelScheduledValues() {},
  setValueAtTime(v) { this.value = v; },
  linearRampToValueAtTime(v) { this.value = v; },
  setTargetAtTime(v) { this.value = v; }
});
const node = () => ({ gain: gainParam(), connect() {}, disconnect() {} });
let audioCtx;
global.AudioContext = class {
  constructor() {
    this.currentTime = 0;
    this.state = 'running';
    this.destination = node();
    audioCtx = this;
  }
  resume() {}
  createGain() { return node(); }
  createPeriodicWave() { return {}; }
  createOscillator() {
    return {
      type: 'sine',
      frequency: { setValueAtTime() {} },
      setPeriodicWave() {},
      connect() {},
      start() {},
      stop() {}
    };
  }
};
global.setInterval = () => 1;
global.clearInterval = () => {};
global.setTimeout = () => {};

W.instruments = {
  prepare() {},
  output: node,
  mixer() { return { leadGain: node(), backGain: node() }; },
  isHarp: kind => kind === 'reed' || kind === 'bright',
  expression: () => ({}),
  durationFor: d => d,
  reed: (bus, m, t, d, expressive, style) => log.push({ m, t, d, resumeSeconds: style?.resumeSeconds }),
  accompaniment() {}
};

const EPS = 1e-4;
// Install the silent context before the first virtual-clock assignment.
W.sound.init();
const stats = {
  songsChecked: 0,
  songsWithTiming: 0,
  earlyNotes: 0,
  checkedGoTrue: 0,
  checkedGoFalse: 0,
  checkedSeek: 0,
  crossTieLate: 0,
  checkedRetime: 0,
  checkedLoop: 0
};
const anomalies = [];
const fail = (id, index, kind, detail) => anomalies.push({ id, index, kind, ...detail });
const brief = ev => ev ? { t: +ev.t.toFixed(5), d: +ev.d.toFixed(5), resumeSeconds: ev.resumeSeconds } : null;
const approx = (a, b, eps = EPS) => Math.abs(a - b) <= eps;

function advance(player, seconds) {
  const end = audioCtx.currentTime + seconds;
  while (audioCtx.currentTime + 0.2 < end) {
    audioCtx.currentTime += 0.2;
    player.update();
  }
  audioCtx.currentTime = end;
  player.update();
}

let clockNow = 10;
const nextTime = () => (clockNow += 10);

for (const song of W.library) {
  const ref = song.reference || song.id;
  // Even fixed-tempo practice scores must start and wrap at the right time.
  stats.songsChecked++;
  if (W.voiceTiming?.[ref] || W.worldVoiceTiming?.[ref]) stats.songsWithTiming++;

  const notes = W.arrange(W.parse(song.src, song.root, song.meter), 0);
  const p = new W.sound.Player();
  p.set(notes, {
    song, meter: song.meter, bpm: song.bpm, pickup: song.pickup,
    repeat: song.repeat, sound: 'reed', expressive: false, backing: 0, countIn: 0
  });
  const { sequence, clock } = p.plan;

  for (let idx = 0; idx < sequence.length; idx++) {
    const s = sequence[idx];

    // 1. Cross-tie late onset check
    if (s.continued && idx > 0) {
      let headIdx = idx - 1;
      while (headIdx > 0 && sequence[headIdx].continued) headIdx--;
      const head = sequence[headIdx];
      if (head.n.m !== null && head.playBeat != null && head.playBeat > s.beat + 0.002) {
        stats.crossTieLate++;
        const cutBeat = (s.beat + head.playBeat) / 2;
        const cutTime = clock.at(cutBeat);
        const t0 = nextTime();
        audioCtx.currentTime = t0;
        log.length = 0;
        p.seek(cutBeat, true);
        const waitSec = head.playTime - cutTime;
        advance(p, waitSec + 0.1);
        const ev = log.find(e => e.m === head.n.m && approx(e.t, t0 + 0.045 + waitSec, 5e-4));
        if (!ev || !approx(ev.d, head.playSeconds) || ev.resumeSeconds !== undefined) {
          fail(song.id, head.i, 'cross-tie-late', { waitSec, ev: brief(ev) });
        }
        p.pause();
      }
    }

    if (s.continued || s.n.m === null || s.playTime == null) continue;
    const leadSec = s.time - s.playTime;
    if (leadSec <= 0.005) continue;

    stats.earlyNotes++;

    // Align cursor near s.beat so repeat-pass occurrences resolve to this sequence entry
    p.seek(Math.max(0, s.beat - 0.001), false);

    // 2a. go(s.i, true)
    let t0 = nextTime();
    audioCtx.currentTime = t0;
    log.length = 0;
    p.go(s.i, true);
    stats.checkedGoTrue++;
    if (p.current !== s.i || !log.length || log[0].m !== s.n.m ||
        !approx(log[0].t, t0 + 0.045) || !approx(log[0].d, s.playSeconds) ||
        log[0].resumeSeconds !== undefined) {
      fail(song.id, s.i, 'go-true', { current: p.current, ev: brief(log[0]), expD: s.playSeconds });
    }
    p.pause();

    // 2b. go(s.i, false) then play(false)
    p.seek(Math.max(0, s.beat - 0.001), false);
    t0 = nextTime();
    audioCtx.currentTime = t0;
    p.go(s.i, false);
    if (p.playing || p.current !== s.i || !approx(p.beat, s.beat, 1e-5)) {
      fail(song.id, s.i, 'go-false-paused', { playing: p.playing, current: p.current, beat: p.beat });
    }
    log.length = 0;
    p.play(false);
    stats.checkedGoFalse++;
    if (!log.length || log[0].m !== s.n.m ||
        !approx(log[0].t, t0 + 0.045) || !approx(log[0].d, s.playSeconds) ||
        log[0].resumeSeconds !== undefined) {
      fail(song.id, s.i, 'go-false-play', { ev: brief(log[0]), expD: s.playSeconds });
    }
    p.pause();

    // 2c. Arbitrary seek inside pre-beat window (s.playBeat, s.beat)
    const seekBeat = (s.playBeat + s.beat) / 2;
    const seekTime = clock.at(seekBeat);
    const remain = s.playTime + s.playSeconds - seekTime;
    if (remain > 0.004) {
      t0 = nextTime();
      audioCtx.currentTime = t0;
      log.length = 0;
      p.seek(seekBeat, true);
      stats.checkedSeek++;
      const elapsed = seekTime - s.playTime;
      const expResume = elapsed > 0.003 ? elapsed : undefined;
      const ev = log[0];
      if (!ev || ev.m !== s.n.m || !approx(ev.t, t0 + 0.045) ||
          !approx(ev.d, remain) ||
          (expResume === undefined ? ev.resumeSeconds !== undefined : !approx(ev.resumeSeconds, expResume))) {
        fail(song.id, s.i, 'seek-prebeat', { ev: brief(ev), remain, expResume });
      }
      p.pause();
    }
  }

  // 3. Spot-check seek -> retime and loop wrap per timing-enabled song
  const early = sequence.find(x => !x.continued && x.n.m !== null && x.playTime != null && x.time - x.playTime > 0.005);
  if (early) {
    const p2 = new W.sound.Player();
    p2.set(notes, {
      song, meter: song.meter, bpm: song.bpm, pickup: song.pickup,
      repeat: song.repeat, sound: 'reed', expressive: false, backing: 0, countIn: 0
    });
    const to = (early.playBeat + early.beat) / 2;
    const t0 = nextTime();
    audioCtx.currentTime = t0;
    p2.seek(to, true);
    audioCtx.currentTime = t0 + 0.045;
    log.length = 0;
    p2.retime(Math.max(30, song.bpm * 0.75));
    stats.checkedRetime++;
    const ev = log[0];
    if (!ev || ev.m !== early.n.m || ev.d <= 0.002 || !(ev.resumeSeconds > 0)) {
      fail(song.id, early.i, 'seek-retime', { ev: brief(ev) });
    }
    p2.pause();
  }

  const firstPlayable = sequence.find(x => !x.continued && x.n.m !== null);
  if (firstPlayable && clock.total > 0.2) {
    const p3 = new W.sound.Player();
    p3.set(notes, {
      song, meter: song.meter, bpm: song.bpm, pickup: song.pickup,
      repeat: song.repeat, loop: true, sound: 'reed', expressive: false, backing: 0, countIn: 0
    });
    const tailBeat = clock.beat(Math.max(0, clock.total - 0.15));
    const t0 = nextTime();
    audioCtx.currentTime = t0;
    log.length = 0; // seek already schedules the next downbeat in its lookahead.
    p3.seek(tailBeat, true);
    const tailDur = clock.total - clock.at(tailBeat);
    advance(p3, tailDur + 0.045 + (firstPlayable.playTime ?? firstPlayable.time) + 0.05);
    stats.checkedLoop++;
    const lapOrigin = t0 + 0.045 + tailDur;
    const expT = lapOrigin + (firstPlayable.playTime ?? firstPlayable.time);
    const expD = firstPlayable.playSeconds ?? firstPlayable.seconds;
    const ev = log.find(e => e.m === firstPlayable.n.m && approx(e.t, expT, 5e-4));
    if (!ev || !approx(ev.d, expD, 5e-4) || ev.resumeSeconds !== undefined) {
      fail(song.id, firstPlayable.i, 'loop-wrap', { expT, expD, ev: brief(ev) });
    }
    p3.pause();
  }
}

const report={ ...stats, anomalies: anomalies.length, failed:[...new Set(anomalies.map(a=>a.id))] };
require('node:fs').writeFileSync(__dirname+'/results/attack-audit.json',JSON.stringify(report,null,2));
console.log(report);
if (anomalies.length) console.log(anomalies.slice(0, 30));
assert.equal(anomalies.length, 0);
