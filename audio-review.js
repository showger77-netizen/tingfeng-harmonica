/* Screen extracted audio melodies for isolated bass accompaniment bleed-through
   and preserve manual pitch edits when re-quantizing audio. */
(() => {
  'use strict';
  const W = window.Wind;
  if (!W) return;

  const TIME_TOL = 0.001;

  function median(arr) {
    const s = arr.slice().sort((a, b) => a - b);
    const mid = s.length >> 1;
    return s.length & 1 ? s[mid] : (s[mid - 1] + s[mid]) * 0.5;
  }

  function isOutlier(notes, i, getM, getTime) {
    if (i < 2 || i >= notes.length - 2) return false;
    const curM = getM(notes[i]);
    if (!Number.isFinite(curM)) return false;
    const curT = getTime(notes[i]);

    const left = [], right = [];
    for (let j = i - 1; j >= 0 && left.length < 6; j--) {
      const m = getM(notes[j]);
      if (!Number.isFinite(m)) continue;
      if (curT != null && getTime(notes[j]) != null && curT - getTime(notes[j]) > 8) break;
      left.push(m);
    }
    for (let j = i + 1; j < notes.length && right.length < 6; j++) {
      const m = getM(notes[j]);
      if (!Number.isFinite(m)) continue;
      if (curT != null && getTime(notes[j]) != null && getTime(notes[j]) - curT > 8) break;
      right.push(m);
    }
    if (left.length < 2 || right.length < 2) return false;

    const leftRef = median(left), rightRef = median(right);
    if (Math.abs(leftRef - rightRef) > 8) return false;
    const ref = Math.min(leftRef, rightRef);
    const drop = ref - curM;
    if (drop < 10) return false;
    if (drop >= 14) return true;

    const prevM = getM(notes[i - 1]), nextM = getM(notes[i + 1]);
    const exactOctave = (Number.isFinite(prevM) && prevM - curM === 12) ||
      (Number.isFinite(nextM) && nextM - curM === 12);
    return !exactOctave && (curM < 60 || drop >= 11);
  }

  // Only an explicit "改为休止" keeps the original attack in the time
  // map. Ordinary gaps and continuation cells never count as new attacks.
  function collectHeads(notes, ranges, restSpans) {
    if (!Array.isArray(notes) || !Array.isArray(ranges) || !notes.length || notes.length !== ranges.length) {
      return null;
    }
    const heads = [];
    for (let k = 0; k < notes.length; k++) {
      const n = notes[k], r = ranges[k];
      if (!n || !Array.isArray(r) || r.length < 2) return null;
      const from = r[0], to = r[1];
      if (!Number.isFinite(from) || !Number.isFinite(to) || from < 0 || to <= from) return null;
      const muted = n.m === null && !!restSpans?.has(k);
      if (muted || n.m != null && !n.hold) {
        heads.push({ k, m: n.m, from, to, time: from, muted });
      }
    }
    return heads;
  }

  function matchExactHeads(rawNotes, heads) {
    if (!Array.isArray(rawNotes) || !heads || heads.length !== rawNotes.length) return false;
    for (let i = 0; i < rawNotes.length; i++) {
      const raw = rawNotes[i];
      if (!raw || !Number.isFinite(raw.m) || !Number.isFinite(raw.start) || !Number.isFinite(raw.end) || raw.end <= raw.start) {
        return false;
      }

      if ((!heads[i].muted && !Number.isFinite(heads[i].m)) || Math.abs(heads[i].from - raw.start) > TIME_TOL || heads[i].to > raw.end + TIME_TOL) {
        return false;
      }
    }
    return true;
  }

  function findBassOutliers(notes) {
    if (!Array.isArray(notes) || notes.length < 7) return [];
    const out = [];
    for (let i = 0; i < notes.length; i++) {
      const n = notes[i];
      if (!n || !Number.isFinite(n.m) || !Number.isFinite(n.start) || !Number.isFinite(n.end)) continue;
      if (isOutlier(notes, i, x => x?.m, x => x?.start)) {
        out.push({ rawIndex: i, m: n.m, start: n.start, end: n.end });
      }
    }
    return out;
  }

  function reviewCandidates(rawNotes, preview, syncData, restSpans) {
    if (!Array.isArray(rawNotes) || !Array.isArray(preview) || !Array.isArray(syncData)) return [];
    if (!preview.length || preview.length !== syncData.length) return [];

    const rawOutliers = findBassOutliers(rawNotes);
    if (!rawOutliers.length && !rawNotes.some(n=>n?.checkBacking)) return [];

    const heads = collectHeads(preview,syncData,restSpans);
    if(!matchExactHeads(rawNotes, heads)) return [];
    // Compare in the original register, even after fitting one or two
    // octaves higher on the C harmonica. Keep individual pitch edits.
    const shifts=heads.flatMap((h,i)=>h.muted?[]:[h.m-rawNotes[i].m]);
    if(!shifts.length)return [];
    const shift=median(shifts);
    const bass=new Set(rawOutliers.map(s=>s.rawIndex));
    return heads.flatMap((h,i)=>{
      if(h.muted)return [];
      if(bass.has(i)&&isOutlier(heads,i,x=>x.muted?null:x.m-shift,x=>x.time))return [{k:h.k,bass:true}];
      if(rawNotes[i].checkBacking&&h.m-shift===rawNotes[i].m)return [{k:h.k,bass:false}];
      return [];
    });
  }
  const mapToPreview=(...args)=>reviewCandidates(...args).map(s=>s.k);

  function revoice(rawNotes, preview, syncData, nextData, meter = '4/4', root = 60, restSpans) {
    if (!Array.isArray(rawNotes) || !rawNotes.length || !nextData || typeof nextData.text !== 'string') return null;
    if (!Number.isInteger(root) || root < 0 || root > 127) return null;

    const oldHeads = collectHeads(preview, syncData, restSpans);
    if (!matchExactHeads(rawNotes, oldHeads)) return null;

    let nextNotes;
    try {
      nextNotes = W.parse(nextData.text, 60, meter);
    } catch {
      return null;
    }
    const newHeads = collectHeads(nextNotes, nextData.ranges);
    if (!matchExactHeads(rawNotes, newHeads)) return null;

    const revised = nextNotes.map(n => ({ ...n }));
    const shift = Number.isFinite(nextData.shift) ? nextData.shift : 0;
    let changes = 0;
    const rests = new Map();

    for (let i = 0; i < rawNotes.length; i++) {
      const m = oldHeads[i].m;
      const startK = newHeads[i].k;
      if (oldHeads[i].muted) {
        let endK = startK;
        while (revised[endK + 1]?.hold) endK++;
        rests.set(startK, endK);
        for (let k = startK; k <= endK; k++) {
          revised[k] = { ...revised[k], m:null, degree:'0', tie:false, hold:false };
        }
        continue;
      }
      if (!Number.isInteger(m) || m < 0 || m > 127) return null;
      const midi = Math.round(m);
      if (midi !== Math.round(rawNotes[i].m) + shift) changes++;

      const deg = W.degree(midi, root);
      revised[startK].m = midi;
      revised[startK].degree = deg;
      for (let k = startK + 1; k < revised.length && revised[k].hold; k++) {
        revised[k].m = midi;
        revised[k].degree = deg;
      }
    }

    return { text: W.serialize(revised), changes, restSpans: rests };
  }

  // Velocities belong to sounding attacks. Never slide the following
  // dynamic onto an earlier note when a rest is inserted or a tie reflows.
  function dynamics(rawNotes, preview, ranges, restSpans) {
    if(!rawNotes?.some(n=>n.velocity!=null))return;
    const heads=collectHeads(preview,ranges,restSpans);
    if(!matchExactHeads(rawNotes,heads))return;
    const v=heads.flatMap((h,i)=>h.muted?[]:[rawNotes[i].velocity]);
    if(v.length&&v.every(x=>Number.isInteger(x)&&x>=1&&x<=127))return v;
  }

  W.audioReview = { findBassOutliers, mapToPreview, reviewCandidates, revoice, dynamics };
})();
