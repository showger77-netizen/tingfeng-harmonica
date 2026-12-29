/* Node.js unit tests for Wind.octaveFit.plan. */
'use strict';

global.window = global;
const assert = require('node:assert/strict');
require('../core.js');
require('../octave-fit.js');

const { plan } = Wind.octaveFit;

// 1. Empty & all-playable (zero changes), including C4 (60), C#7 (97), and optional high D7 (98)
{
  assert.deepEqual(plan([]), { pitches: [], changes: [] });

  const playable = Wind.arrange(Wind.parse("1 2 3 4 | 1''' #1''' |", 60), 0);
  const res = plan(playable, false);
  assert.deepEqual(res.changes, []);
  assert.deepEqual(res.pitches, playable.map(n => n.m));

  // D7 (98): out of range when highD=false, playable when highD=true
  const d7Notes = Wind.parse("1''' 2''' 1'''", 60); // 96, 98, 96
  const snap = JSON.stringify(d7Notes);
  const noHighD = plan(d7Notes, false);
  assert.deepEqual(noHighD.pitches, [96, 86, 96]);
  assert.deepEqual(noHighD.changes, [{ index: 1, from: 98, to: 86 }]);
  assert.equal(JSON.stringify(d7Notes), snap, 'input must not be mutated');

  const withHighD = plan(d7Notes, true);
  assert.deepEqual(withHighD.changes, []);
  assert.deepEqual(withHighD.pitches, [96, 98, 96]);
}

// 2. Extreme low & extreme high notes fit to closest octave near neighbors
{
  const lowAndHigh = [
    { m: 72, len: 1 },
    { m: 38, len: 1 }, // D2 -> D5 (74)
    { m: 76, len: 1 },
    { m: 108, len: 1 }, // C8 -> C5 (72)
    { m: 74, len: 1 },
  ];
  const res = plan(lowAndHigh, false);
  assert.deepEqual(res.pitches, [72, 74, 76, 72, 74]);
  assert.deepEqual(res.changes, [
    { index: 1, from: 38, to: 74 },
    { index: 3, from: 108, to: 72 },
  ]);
}

// 3. Consecutive out-of-range notes preserve melodic contour & avoid direction reversal
{
  // The entire lower line can move up without reversing any step.
  const runLow = [52, 53, 55, 57, 59].map(m => ({ m, len: 1 }));
  const res = plan(runLow, false);
  assert.deepEqual(res.pitches, [64, 65, 67, 69, 71]);
  assert.equal(res.changes.length, 5);

  // Repeated identical out-of-range notes stay in the same octave (never jump octaves)
  const repeatedOut = [{ m: 84, len: 1 }, { m: 48, len: 1 }, { m: 48, len: 1 }, { m: 84, len: 1 }];
  const repRes = plan(repeatedOut, false);
  assert.deepEqual(repRes.pitches, [84, 84, 84, 84]);
}

// 4. Mid-high register neighbors lock out-of-range note into upper playable octave (88 E6, not 64/76)
{
  const upper = [
    { m: 84, len: 1 },
    { m: 86, len: 1 },
    { m: 100, len: 1 }, // E7 -> E6 (88)
    { m: 88, len: 1 },
    { m: 86, len: 1 },
  ];
  const res = plan(upper, false);
  assert.deepEqual(res.pitches, [84, 86, 88, 88, 86]);
}

// 5. Long rest (>= 2 beats) separates phrases so sides do not pull each other
{
  const splitByRest = [
    { m: 84, len: 1 },
    { m: 86, len: 1 },
    { m: 52, len: 1 }, // before rest -> pulled to E6 (88)
    { m: null, len: 4 }, // long rest
    { m: 52, len: 1 }, // after rest -> pulled to E4 (64) by C4/D4
    { m: 60, len: 1 },
    { m: 62, len: 1 },
  ];
  const res = plan(splitByRest, false);
  assert.deepEqual(res.pitches, [84, 86, 88, null, 64, 60, 62]);
}

// 6. Cross-barline tie: all tied parts share the same new MIDI, and changes records attack once
{
  const tied = Wind.parse("5 6 7,:2~ | 7,:2 1 2 0 |", 60, "4/4");
  // In 60 root: 5=67, 6=69, 7,=59 (out of range, tied across barline!), 1=60, 2=62
  const res = plan(tied, false);
  assert.equal(res.pitches[2], 71);
  assert.equal(res.pitches[3], 71);
  assert.deepEqual(res.changes, [{ index: 2, from: 59, to: 71 }]);
}

// 7. 5000-note long score performance & determinism
{
  const longNotes = Array.from({ length: 5000 }, (_, i) => ({
    m: i % 11 === 0 ? null : (i % 7 === 0 ? 48 + (i % 12) : 64 + (i % 12)),
    len: 1,
  }));
  const r1 = plan(longNotes, false);
  const r2 = plan(longNotes, false);
  assert.equal(r1.pitches.length, 5000);
  assert.deepEqual(r1, r2, 'must be deterministic');
  const { byPitch } = Wind.holes(false);
  for (const p of r1.pitches) {
    assert.ok(p === null || byPitch[p]?.length > 0, `invalid pitch ${p}`);
  }
}

console.log('octave_fit.js: all tests passed');
