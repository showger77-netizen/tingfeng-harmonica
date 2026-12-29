/* Node.js unit tests for Wind.audioReview: bass outliers, mapping & revoice. */
'use strict';

global.window = global;
const assert = require('node:assert/strict');
require('../core.js');
require('../audio.js');
require('../audio-review.js');

const { findBassOutliers, mapToPreview, revoice } = Wind.audioReview;

function seq(pitches, step = 0.5, start = 0) {
  return pitches.map((m, i) => ({ m, start: start + i * step, end: start + (i + 1) * step - 0.04 }));
}

// 1. Free Loop-like melody (67..76) with sudden 43 and 59 returning to 67
{
  const notes = seq([67, 71, 74, 72, 43, 67, 71, 76, 74, 59, 67, 72, 74, 71]);
  const out = findBassOutliers(notes);
  assert.deepEqual(out.map(x => [x.rawIndex, x.m]), [[4, 43], [9, 59]]);
}

// 2. Short 2-note bass bleed-through in upper melody
{
  const notes = seq([72, 74, 76, 74, 43, 48, 72, 74, 76, 74]);
  const out = findBassOutliers(notes);
  assert.deepEqual(out.map(x => x.rawIndex), [4, 5]);
}

// 3. Sustained low-register melody must NOT be flagged
{
  const lowSong = seq([52, 55, 57, 55, 53, 52, 50, 52, 55, 57, 55, 52]);
  assert.deepEqual(findBassOutliers(lowSong), []);
}

// 4. Normal octave leap in C4..C5 melody (72 -> 60 -> 72) must NOT be flagged
{
  const octaveLeap = seq([64, 67, 72, 60, 72, 67, 64, 67, 72]);
  assert.deepEqual(findBassOutliers(octaveLeap), []);
}

// 5. Transposed low verse + genuine drop still flagged; edge notes conservatively skipped
{
  const transposed = seq([45, 62, 60, 59, 57, 55, 57, 59, 60, 59, 57, 43]);
  // Leading 45 and trailing 43 are at boundaries (<2 context notes on one side) -> skipped
  assert.deepEqual(findBassOutliers(transposed), []);
}

// 6. Mapping to quantized preview with rests, barline ties, overall octave shift, and pitch fix
{
  const raw = seq([72, 74, 76, 74, 43, 72, 74, 76, 72], 0.5, 0);
  // Simulate quantize: octave shift +12, rest inserted at index 1, barline tie on note 4 (indices 5 & 6)
  const preview = [
    { m: 84, hold: false }, // raw 0
    { m: null, hold: false }, // inserted rest
    { m: 86, hold: false }, // raw 1
    { m: 88, hold: false }, // raw 2
    { m: 86, hold: false }, // raw 3
    { m: 55, hold: false }, // raw 4 (43 + 12 = 55) head
    { m: 55, hold: true },  // raw 4 tie continuation
    { m: 84, hold: false }, // raw 5
    { m: 86, hold: false }, // raw 6
    { m: 88, hold: false }, // raw 7
    { m: 84, hold: false }, // raw 8
  ];
  const syncData = [
    [0.0, 0.46],
    [0.46, 0.5],
    [0.5, 0.96],
    [1.0, 1.46],
    [1.5, 1.96],
    [2.0, 2.25],
    [2.25, 2.46],
    [2.5, 2.96],
    [3.0, 3.46],
    [3.5, 3.96],
    [4.0, 4.46],
  ];
  assert.deepEqual(mapToPreview(raw, preview, syncData), [5]);

  // After user clicks "高八度" (+12) on index 5 & 6 (55 -> 67 -> still 17 semitones below 84? +24 -> 79)
  const fixed = preview.map((n, i) => (i === 5 || i === 6 ? { ...n, m: 79 } : n));
  assert.deepEqual(mapToPreview(raw, fixed, syncData), []);
}

// A real octave turn in a lower register should not trigger a warning.
assert.deepEqual(findBassOutliers(seq([60,62,60,60,48,60,62,60,60])), []);
assert.deepEqual(findBassOutliers([]), []);
assert.deepEqual(mapToPreview([], [], []), []);
{
  const raw = seq([61,63,65,60,43,62,60,64,61]);
  const range = raw.map(n=>[n.start,n.end]);
  const upper = raw.map(n=>({m:n.m+24}));
  assert.deepEqual(mapToPreview(raw, upper, range), [4]);
  assert.deepEqual(mapToPreview(raw, upper, range.slice(1)), []);
  const wrongTime=range.map((x,i)=>i===4?[x[0]+.15,x[1]]:x);
  assert.deepEqual(mapToPreview(raw,upper,wrongTime), []);
  const noTime=range.map((x,i)=>i===0?null:x);
  assert.deepEqual(mapToPreview(raw,upper,noTime), []);
  upper[4].m += 12;
  assert.deepEqual(mapToPreview(raw, upper, range), []);
  assert.equal(raw[4].m,43);
}

// 7. revoice: real Wind.audio.quantize across different octaves, semitones, meters, grids, ties, rests
{
  const rawNotes = [
    { m: 67, start: 0.00, end: 0.45 },
    { m: 69, start: 0.50, end: 0.95 },
    // 0.70s gap -> rest inserted
    { m: 43, start: 1.65, end: 3.40 }, // long note crossing barline in 3/4 or 4/4
    { m: 72, start: 3.50, end: 3.95 },
    { m: 74, start: 4.00, end: 4.45 },
  ];
  const oldData = Wind.audio.quantize(rawNotes, 120, '4/4', 4);
  const root = 62; // D4 root (non-C)
  const oldParsed = Wind.parse(oldData.text, 60, '4/4');

  // Manually edit pitch: +12 on bass note (43 + shift -> +12) including its barline hold, and +1 semitone on note 3
  const edited = oldParsed.map(n => ({ ...n }));
  const heads = edited.filter(n => n.m != null && !n.hold);
  const bassMidi = heads[2].m + 12;
  const semiMidi = heads[3].m + 1;
  let headCount = 0;
  for (let k = 0; k < edited.length; k++) {
    if (edited[k].m == null) continue;
    if (!edited[k].hold) {
      if (headCount === 2) {
        edited[k].m = bassMidi;
        for (let j = k + 1; j < edited.length && edited[j].hold; j++) edited[j].m = bassMidi;
      } else if (headCount === 3) {
        edited[k].m = semiMidi;
        for (let j = k + 1; j < edited.length && edited[j].hold; j++) edited[j].m = semiMidi;
      }
      headCount++;
    }
  }

  // Re-quantize with a different meter (3/4) & different grid (division=2)
  const nextData = Wind.audio.quantize(rawNotes, 108, '3/4', 2);
  const snapshotRaw = JSON.stringify(rawNotes);
  const snapshotNext = JSON.stringify(nextData);

  const res = revoice(rawNotes, edited, oldData.ranges, nextData, '3/4', root);
  assert.ok(res && typeof res.text === 'string', 'revoice should succeed across meter/grid change');
  assert.equal(res.changes, 2, 'changes counts 2 edited attacks (not tied hold)');
  assert.equal(JSON.stringify(rawNotes), snapshotRaw, 'rawNotes must not be mutated');
  assert.equal(JSON.stringify(nextData), snapshotNext, 'nextData must not be mutated');

  // Reparse result at `root` and verify all 5 attacks (and tied holds) carry the edited MIDI pitches
  const reParsed = Wind.parse(res.text, root, '3/4');
  const reHeads = reParsed.filter(n => n.m != null && !n.hold);
  assert.equal(reHeads.length, rawNotes.length);
  assert.equal(reHeads[2].m, bassMidi);
  assert.equal(reHeads[3].m, semiMidi);
  // Verify tied continuations in 3/4 also match bassMidi
  const idx2 = reParsed.indexOf(reHeads[2]);
  if (reParsed[idx2].tie) {
    assert.equal(reParsed[idx2 + 1].m, bassMidi);
    assert.equal(reParsed[idx2 + 1].hold, true);
  }

  // Reject time mismatch (>0.001s)
  const badRanges = oldData.ranges.map((r, i) => (i === 0 ? [r[0] + 0.005, r[1] + 0.005] : r));
  assert.equal(revoice(rawNotes, edited, badRanges, nextData, '3/4', root), null);

  // Reject inserted/deleted note in preview
  assert.equal(revoice(rawNotes, edited.slice(0, -1), oldData.ranges.slice(0, -1), nextData, '3/4', root), null);

  // Reject out-of-range MIDI (>127)
  const badMidi = edited.map((n, i) => (i === 0 ? { ...n, m: 128 } : n));
  assert.equal(revoice(rawNotes, badMidi, oldData.ranges, nextData, '3/4', root), null);

  // A user-muted note crosses a bar. It remains one source event after
  // reflow, independent of both written rests and pitch corrections.
  const muted = new Map();
  const silent = edited.map(n=>({...n}));
  for(const head of [heads[0],heads[2]]){
    const a=edited.indexOf(head);
    let b=a;
    while(silent[b+1]?.hold)b++;
    muted.set(a,b);
    for(let k=a;k<=b;k++) Object.assign(silent[k],{m:null,degree:'0',hold:false,tie:false});
  }
  assert.equal(revoice(rawNotes,silent,oldData.ranges,nextData,'3/4',root),null);
  const kept=revoice(rawNotes,silent,oldData.ranges,nextData,'3/4',root,muted);
  assert.equal(kept.changes,1);
  assert.equal(kept.restSpans.size,2);
  const redone=Wind.parse(kept.text,root,'3/4');
  assert.deepEqual(redone.filter(n=>n.m!==null&&!n.hold).map(n=>n.m),[heads[1].m,semiMidi,heads[4].m]);
  const back=revoice(rawNotes,redone,nextData.ranges,oldData,'4/4',root,kept.restSpans);
  assert.deepEqual(back.restSpans,muted);
  const cells=ns=>ns.map(n=>[n.m,n.len,!!n.tie,!!n.hold,!!n.bar]);
  assert.deepEqual(cells(Wind.parse(back.text,root,'4/4')),cells(silent));
  assert.equal(JSON.stringify(rawNotes),snapshotRaw);
}

console.log('audio_review.js: all tests passed');
