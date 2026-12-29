/* Node.js tests for Wind.melodySearch across languages, distortions, negatives & abort. */
'use strict';

global.window = global;
const assert = require('node:assert/strict');

for (const f of [
  'core', 'rhythm', 'library', 'assets/pop', 'catalog', 'assets/jay',
  'easybook', 'assets/world', 'collections', 'assets/pop-timing',
  'assets/world-timing', 'timing', 'playback', 'match-tempo',
  'calibration', 'melody-search',
]) {
  require('../' + f + '.js');
}

const W = Wind;

function makeEvents(song, {
  startFrac = 0.25,
  durSec = 26,
  bpmScale = 1.0,
  shift = 0,
  octaveFlipEvery = 0,
  wrongNoteAt = -1,
  deleteEvery = 0,
  insertAt = -1,
  jitter = 0,
  introSec = 0,
  outroSec = 0,
} = {}) {
  const ns = W.parse(song.src, song.root, song.meter || '4/4');
  const line = W.calibration.scoreLine(song, ns);
  const bpm = W.timing.base(song) * bpmScale;
  const spb = 60 / bpm;
  const i0 = Math.floor(line.length * startFrac);
  const baseBeat = line[i0].beat;
  const events = [];

  if (introSec > 0) {
    for (let t = 0.2; t < introSec - 0.3; t += 0.45) {
      events.push({ time: t, m: 55 + (Math.floor(t * 7) % 11) });
    }
  }

  const offset = introSec + 0.5;
  for (let k = i0, j = 0; k < line.length; k++, j++) {
    const relTime = (line[k].beat - baseBeat) * spb;
    if (relTime > durSec) break;
    if (deleteEvery && j % deleteEvery === 3) continue;
    let m = line[k].m + shift;
    if (octaveFlipEvery && j % octaveFlipEvery === 2) m += (j % 2 === 0 ? 12 : -12);
    if (j === wrongNoteAt) m += 2;
    const jit = jitter ? (((j * 37) % 11) - 5) * (jitter / 5) : 0;
    const t = offset + relTime + jit;
    if (!events.length || t > events[events.length - 1].time) {
      events.push({ time: t, m });
    }
    if (j === insertAt && k + 1 < line.length) {
      const nextT = offset + (line[k + 1].beat - baseBeat) * spb;
      if (nextT - t > 0.12) {
        events.push({ time: (t + nextT) * 0.5, m: m + 3 });
      }
    }
  }

  if (outroSec > 0 && events.length) {
    const lastT = events[events.length - 1].time;
    for (let t = lastT + 0.6; t < lastT + outroSec; t += 0.5) {
      events.push({ time: t, m: 50 + (Math.floor(t * 5) % 9) });
    }
  }

  return { events, expectedBpm: bpm, expectedStartIndex: line[i0].index, ns };
}

async function run() {
  // Pick representative non-exercise songs across Chinese, English, Japanese
  const cnSong = W.library.find(s => s.id === 'jay-qinghuaci') || W.library.find(s => s.lang === '华语' && s.category !== '练习');
  const enSong = W.library.find(s => s.id === 'free') || W.library.find(s => s.lang === '英语' && s.category !== '练习');
  const jpSong = W.library.find(s => s.id === 'always') || W.library.find(s => s.lang === '日语' && s.category !== '练习');
  assert.ok(cnSong && enSong && jpSong, 'Expected Chinese, English, and Japanese catalog songs');

  // 1. Chinese middle excerpt + semitone shift (+5) + octave flip + speed change (0.85x)
  {
    const { events, expectedBpm, ns } = makeEvents(cnSong, {
      startFrac: 0.3, durSec: 26, bpmScale: 0.85, shift: 5, octaveFlipEvery: 6, jitter: 0.015,
    });
    const res = await W.melodySearch.find(events);
    assert.ok(res, 'Chinese song should match');
    assert.equal(res.id, cnSong.id);
    assert.ok(Number.isInteger(res.index) && res.index >= 0 && res.index < ns.length);
    assert.ok(res.matches >= 14 && res.span >= 8);
    assert.ok(Math.abs(res.bpm - expectedBpm) / expectedBpm < 0.025, `bpm ${res.bpm} vs ${expectedBpm}`);
  }

  // 2. English long recording (2+ min with intro + outro) + wrong note + insertions/deletions
  {
    const { events, expectedBpm } = makeEvents(enSong, {
      startFrac: 0.2, durSec: 36, bpmScale: 1.08, shift: -3,
      wrongNoteAt: 9, deleteEvery: 11, insertAt: 14, jitter: 0.018,
      introSec: 16, outroSec: 20,
    });
    const res = await W.melodySearch.find(events);
    assert.ok(res, 'English song with intro/outro/errors should match');
    assert.equal(res.id, enSong.id);
    assert.ok(Math.abs(res.bpm - expectedBpm) / expectedBpm < 0.025);
  }

  // 3. Japanese song with tempo scale & repeated-note resilience
  {
    const { events, expectedBpm } = makeEvents(jpSong, {
      startFrac: 0.15, durSec: 28, bpmScale: 0.92, shift: 2, jitter: 0.012,
    });
    const res = await W.melodySearch.find(events);
    assert.ok(res, 'Japanese song should match');
    assert.equal(res.id, jpSong.id);
    assert.ok(Math.abs(res.bpm - expectedBpm) / expectedBpm < 0.025);
  }

  // 4. Negative: too short (<14 notes or <8 seconds)
  {
    const shortNotes = Array.from({ length: 12 }, (_, i) => ({ time: i * 0.8, m: 60 + (i % 7) }));
    assert.equal(await W.melodySearch.find(shortNotes), null);

    const shortSec = Array.from({ length: 18 }, (_, i) => ({ time: i * 0.35, m: 60 + (i % 7) }));
    assert.equal(await W.melodySearch.find(shortSec), null);
  }

  // 5. Negative: repetitive single-note / two-note sequence
  {
    const repeated = Array.from({ length: 30 }, (_, i) => ({ time: i * 0.5, m: 64 }));
    assert.equal(await W.melodySearch.find(repeated), null);

    const trill = Array.from({ length: 30 }, (_, i) => ({ time: i * 0.5, m: i % 2 ? 64 : 67 }));
    assert.equal(await W.melodySearch.find(trill), null);
  }

  // 6. Negative: deterministic random unrelated melody
  {
    let seed = 135792468;
    const rand = () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296);
    const randomMel = [];
    let t = 0;
    for (let i = 0; i < 40; i++) {
      randomMel.push({ time: t, m: 58 + Math.floor(rand() * 20) });
      t += 0.25 + rand() * 0.55;
    }
    assert.equal(await W.melodySearch.find(randomMel), null);
  }

  // 7. Negative: exercise songs must never be returned
  {
    const ex = W.library.find(s => s.category === '练习');
    if (ex) {
      const { events } = makeEvents(ex, { startFrac: 0, durSec: 25 });
      const res = await W.melodySearch.find(events);
      assert.ok(!res || res.id !== ex.id, 'Exercise song must be excluded');
    }
  }

  // 8. Cancellation and immediate re-query
  {
    const { events } = makeEvents(cnSong, { startFrac: 0.25, durSec: 24 });
    const ac = new AbortController();
    const pAborted = W.melodySearch.find(events, { signal: ac.signal });
    ac.abort();
    assert.equal(await pAborted, null, 'Aborted search should resolve to null');

    const resAgain = await W.melodySearch.find(events);
    assert.ok(resAgain && resAgain.id === cnSong.id, 'Subsequent query after abort must succeed');
  }

  console.log('melody_search.js: all tests passed');
}

run().catch(err => {
  console.error(err);
  process.exit(1);
});
