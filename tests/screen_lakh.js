/* Screen Lakh MIDI files from stdin ([path, base64]) for clean lead vocal/melody tracks. */
'use strict';

const readline = require('readline');

globalThis.window = globalThis;
globalThis.Wind = {};
require('../core.js');
require('../formats.js');

const W = globalThis.Wind;

const POSITIVE_NAME = /\b(lead\s*vocals?|lead\s*vox|lead\s*voice|main\s*vocals?|vocals?|vox|voice|singing|singer|melody|melodie|melodia|mélodie|canto|cantus|gesang|stimme|chant|voix|vokal|zang)\b|主唱|主旋律|人声|人聲|领唱|領唱|主音/i;
const LEAD_NAME = /\b(lead\s*vocals?|lead\s*vox|lead\s*voice|main\s*vocals?|melody|melodie|melodia|mélodie|canto)\b|主唱|主旋律|领唱|領唱/i;
const EXCLUDE_NAME = /\b(back(ing)?(\s*voc(al)?s?)?|bgv|harmony|harmonies|chorus|choir|choral|ensemble|synth|guitar|gtr|bass|piano|keys|keyboard|organ|pad|strings?|brass|sax|flute|trumpet|violin|cello|drum|perc|arp|seq|chords?|comp|rhythm|intro|outro|solo|lick|riff|fill|cue|click|guide|karaoke|alt)\b|和声|和聲|伴唱|合唱|伴奏|吉他|贝斯|貝斯|钢琴|鋼琴|弦乐|弦樂|鼓/i;
const VALID_METER = /^(?:[2346]|9|12)\/[248]$/;

function buildClock(tempos) {
  if (!Array.isArray(tempos) || !tempos.length) return null;
  const sorted = [...tempos]
    .filter(c => Number.isFinite(c?.at) && Number.isFinite(c?.bpm) && c.bpm >= 20 && c.bpm <= 300)
    .sort((a, b) => a.at - b.at || (a.priority || 0) - (b.priority || 0));
  if (!sorted.length) return null;
  const marks = [{ at: 0, bpm: sorted[0].bpm }];
  for (const c of sorted) {
    const last = marks.at(-1);
    if (c.at <= last.at + 1e-8) last.bpm = c.bpm;
    else marks.push({ at: c.at, bpm: c.bpm });
  }
  const steps = marks.filter((c, i) => !i || Math.abs(c.bpm - marks[i - 1].bpm) > 1e-8);
  const sec = [0];
  for (let i = 1; i < steps.length; i++) {
    sec.push(sec[i - 1] + (steps[i].at - steps[i - 1].at) * 60 / steps[i - 1].bpm);
  }
  return beat => {
    let lo = 0, hi = steps.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (steps[mid].at <= beat) lo = mid;
      else hi = mid - 1;
    }
    return sec[lo] + (beat - steps[lo].at) * 60 / steps[lo].bpm;
  };
}

function evaluatePart(part, partIndex, clock, fileSeconds) {
  const trackName = String(part?.name || '').split(' · ')[0].trim();
  if (!POSITIVE_NAME.test(trackName) || EXCLUDE_NAME.test(trackName)) return null;
  const raw = Array.isArray(part?.ns) ? [...part.ns] : [];
  if (raw.length < 100) return null;
  raw.sort((a, b) => a.t - b.t || b.m - a.m);

  const mel = [];
  let simulCount = 0;
  let overlapCount = 0;
  for (const n of raw) {
    const last = mel.at(-1);
    if (last && n.t < last.end && n.t - last.t < 0.055) {
      simulCount++;
      if (n.m > last.m) mel[mel.length - 1] = n;
    } else {
      if (last && n.t < last.end - 0.12) overlapCount++;
      mel.push(n);
    }
  }

  const attacks = mel.length;
  if (attacks < 100) return null;
  const simulRatio = simulCount / raw.length;
  const overlapRatio = overlapCount / raw.length;
  if (simulRatio > 0.12 || overlapRatio > 0.25) return null;

  const startBeat = mel[0].t;
  const endBeat = mel.at(-1).end;
  const spanBeats = endBeat - startBeat;
  const seconds = clock(endBeat) - clock(startBeat);
  if (!Number.isFinite(seconds) || seconds < 100 || seconds > 650) return null;
  if (!(fileSeconds > 0) || seconds / fileSeconds < 0.65) return null;

  const bpm = spanBeats > 0 ? (60 * spanBeats) / seconds : 0;
  if (!Number.isFinite(bpm) || bpm < 35 || bpm > 230) return null;

  const density = attacks / seconds;
  if (density < 0.35 || density > 7.5) return null;

  let minM = 127, maxM = 0, sameCount = 0, hugeJumps = 0;
  const pitches = new Set();
  for (let i = 0; i < attacks; i++) {
    const m = mel[i].m;
    if (m < minM) minM = m;
    if (m > maxM) maxM = m;
    pitches.add(m);
    if (i > 0) {
      const diff = Math.abs(m - mel[i - 1].m);
      if (diff === 0) sameCount++;
      else if (diff > 14) hugeJumps++;
    }
  }
  const pitchSpan = maxM - minM;
  if (pitchSpan > 37 || pitches.size < 5) return null;
  const sameRatio = sameCount / (attacks - 1);
  const hugeJumpRatio = hugeJumps / (attacks - 1);
  if (sameRatio > 0.72 || hugeJumpRatio > 0.12) return null;

  const coverage = Math.min(1, seconds / fileSeconds);
  let quality = 0;
  quality += LEAD_NAME.test(trackName) ? 25 : 15;
  quality += coverage * 25;
  quality += Math.max(0, 1 - simulRatio * 4 - overlapRatio * 2) * 20;
  quality += Math.max(0, 1 - hugeJumpRatio * 6) * 12;
  quality += (pitchSpan >= 10 && pitchSpan <= 28 ? 8 : 4);
  quality += (density >= 0.8 && density <= 4.5 ? 10 : 5);

  return { partIndex, seconds, attacks, bpm, trackName, quality };
}

function screenRecord(filePath, b64) {
  const buf = Buffer.from(b64, 'base64');
  const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
  return W.files.readMIDI(ab, ({ parts, meter, tempos }) => {
    if (!VALID_METER.test(meter)) return null;
    const clock = buildClock(tempos);
    if (!clock || !Array.isArray(parts) || !parts.length) return null;
    let maxEnd = 0;
    for (const p of parts) if (p?.end > maxEnd) maxEnd = p.end;
    const fileSeconds = clock(maxEnd);
    if (!Number.isFinite(fileSeconds) || fileSeconds < 100 || fileSeconds > 900) return null;

    let best = null;
    for (let i = 0; i < parts.length; i++) {
      const cand = evaluatePart(parts[i], i, clock, fileSeconds);
      if (cand && (!best || cand.quality > best.quality)) best = cand;
    }
    if (!best) return null;
    return [
      filePath,
      best.partIndex,
      +best.seconds.toFixed(3),
      best.attacks,
      +best.bpm.toFixed(3),
      meter,
      best.trackName,
      +best.quality.toFixed(2),
    ];
  });
}

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on('line', line => {
  const trimmed = line.trim();
  if (!trimmed) return;
  try {
    const item = JSON.parse(trimmed);
    if (!Array.isArray(item) || typeof item[0] !== 'string' || typeof item[1] !== 'string') return;
    const out = screenRecord(item[0], item[1]);
    if (out) process.stdout.write(JSON.stringify(out) + '\n');
  } catch {
    // Skip malformed or unparseable MIDI records without logging.
  }
});
