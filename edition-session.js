/* Convert a saved practice session when a catalog entry is replaced by another edition. */
(() => {
  'use strict';
  const W = window.Wind;
  const EPS = 1e-6;
  const {clamp}=W, {speed:cleanSpeed,base:baseTempo}=W.timing;

  function parseNotes(song) {
    if (!song || typeof song.src !== 'string' || !Number.isInteger(song.root)) return null;
    try {
      const ns = W.parse(song.src, song.root, song.meter || '4/4');
      return Array.isArray(ns) && ns.length ? ns : null;
    } catch {
      return null;
    }
  }

  function noteAt(notes, beat, lo = 0, hi = notes.length - 1) {
    let idx = lo;
    for (let i = lo; i <= hi; i++) {
      if (notes[i].beat <= beat + EPS) idx = i;
      else break;
    }
    return idx;
  }

  function nearestStart(notes, target) {
    let best = 0, bestDist = Math.abs(notes[0].beat - target);
    if (bestDist <= EPS) return 0;
    for (let i = 1; i < notes.length; i++) {
      const d = Math.abs(notes[i].beat - target);
      if (d <= EPS) return i;
      if (d < bestDist - EPS) { best = i; bestDist = d; }
    }
    return best;
  }

  function nearestEnd(notes, target) {
    let best = 0, bestDist = Math.abs(notes[0].beat + notes[0].len - target);
    if (bestDist <= EPS) return 0;
    for (let i = 1; i < notes.length; i++) {
      const d = Math.abs(notes[i].beat + notes[i].len - target);
      if (d <= EPS) return i;
      if (d < bestDist - EPS || (Math.abs(d - bestDist) <= EPS && bestDist > EPS)) {
        best = i; bestDist = d;
      }
    }
    return best;
  }

  function convertEditionSession(old, from, to, scale = 1, start = 0) {
    if (!old || typeof old !== 'object') return null;
    if (!Number.isFinite(scale) || scale <= 0 || !Number.isFinite(start)) return null;
    const fromNotes = parseNotes(from), toNotes = parseNotes(to);
    if (!fromNotes || !toNotes) return null;

    const fromEnd = fromNotes.at(-1).beat + fromNotes.at(-1).len;
    const toEnd = toNotes.at(-1).beat + toNotes.at(-1).len;
    const out = { ...old };

    const hasOldAB = Number.isInteger(old.a) && Number.isInteger(old.b) &&
      old.a >= 0 && old.a <= old.b && old.b < fromNotes.length;

    let oldAbs;
    if (hasOldAB) {
      const oldAStart = fromNotes[old.a].beat;
      const oldLoopLen = fromNotes[old.b].beat + fromNotes[old.b].len - oldAStart;
      if (Number.isFinite(old.pos) && old.pos >= 0) {
        oldAbs = oldAStart + clamp(old.pos, 0, Math.max(0, oldLoopLen - 1e-4));
      } else if (Number.isInteger(old.index) && old.index >= 0 && old.index < fromNotes.length) {
        oldAbs = fromNotes[clamp(old.index, old.a, old.b)].beat;
      } else {
        oldAbs = oldAStart;
      }
    } else if (Number.isFinite(old.pos) && old.pos >= 0) {
      oldAbs = clamp(old.pos, 0, Math.max(0, fromEnd - 1e-4));
    } else if (Number.isInteger(old.index) && old.index >= 0 && old.index < fromNotes.length) {
      oldAbs = fromNotes[old.index].beat;
    } else {
      oldAbs = 0;
    }

    let newA = null, newB = null;
    if (hasOldAB) {
      const rawA = start + scale * fromNotes[old.a].beat;
      const rawBEnd = start + scale * (fromNotes[old.b].beat + fromNotes[old.b].len);
      if (rawBEnd > EPS && rawA < toEnd - EPS) {
        const targetA = clamp(rawA, 0, Math.max(0, toEnd - EPS));
        const targetBEnd = clamp(rawBEnd, EPS, toEnd);
        newA = nearestStart(toNotes, targetA);
        newB = nearestEnd(toNotes, targetBEnd);
        if (newA > newB) {
          const k = noteAt(toNotes, (targetA + targetBEnd) * 0.5);
          newA = k; newB = k;
        }
      }
    }
    out.a = newA;
    out.b = newB;

    const newAbs = start + scale * oldAbs;
    if (newA !== null) {
      const loopStart = toNotes[newA].beat;
      const loopEnd = toNotes[newB].beat + toNotes[newB].len;
      const clamped = clamp(newAbs, loopStart, Math.max(loopStart, loopEnd - 1e-4));
      const relPos = clamped - loopStart;
      out.pos = Math.abs(relPos) < 1e-9 ? 0 : relPos;
      out.index = noteAt(toNotes, clamped, newA, newB);
    } else {
      const clamped = clamp(newAbs, 0, Math.max(0, toEnd - 1e-4));
      out.pos = Math.abs(clamped) < 1e-9 ? 0 : clamped;
      out.index = noteAt(toNotes, clamped, 0, toNotes.length - 1);
    }

    const fromBase = baseTempo(from), toBase = baseTempo(to);
    // Keep the elapsed time of a real recording. Never label a clamped
    // estimate as a match when it falls outside the supported tempo range.
    const rawCal=W.calibration.valid(old.calibration);
    const newCal=rawCal&&W.calibration.valid({...rawCal,bpm:rawCal.bpm*scale});
    if (newCal) out.calibration = newCal;
    else delete out.calibration;

    const oldEffBase = rawCal?.bpm ?? fromBase;
    const newEffBase = newCal ? newCal.bpm : toBase;
    const manualSlow = !!old.tempoSet && Number.isFinite(old.bpm) && old.bpm >= 15 && old.bpm < oldEffBase - EPS;
    if (manualSlow) {
      const ratio = old.bpm / oldEffBase;
      const nextBpm = cleanSpeed(newEffBase * ratio);
      out.bpm = Math.min(nextBpm, cleanSpeed(newEffBase));
      out.tempoSet = out.bpm < cleanSpeed(newEffBase) - EPS;
    } else {
      out.bpm = cleanSpeed(newEffBase);
      out.tempoSet = false;
    }

    return out;
  }

  W.convertEditionSession = convertEditionSession;
})();
