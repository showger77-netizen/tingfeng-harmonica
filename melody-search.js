/* Offline melody identification against the local non-exercise catalog. */
(() => {
  'use strict';
  const W = window.Wind;
  if (!W) return;

  const MOD = 12;
  const NGRAM_K = 4; // 5-note (4-interval) pitch-class n-gram: 12^4 = 20736
  const KEY_SPACE = 20736;
  const MIN_NOTES = 14;
  const MIN_SPAN = 8;
  const BUILD_CHUNK = 90;

  const yieldTurn = () => new Promise(resolve => setTimeout(resolve, 0));

  function packKey(d0, d1, d2, d3) {
    return (((d0 * MOD + d1) * MOD + d2) * MOD + d3) | 0;
  }

  function extractPcs(song) {
    try {
      const ns = W.parse(song.src, song.root, song.meter || '4/4');
      const pcs = [];
      for (let i = 0; i < ns.length; i++) {
        const n = ns[i];
        if (n.m != null && !n.hold) {
          pcs.push(((Math.round(n.m) % MOD) + MOD) % MOD);
        }
      }
      return pcs;
    } catch {
      return null;
    }
  }

  function addNgrams(pcs, outSet) {
    if (!pcs || pcs.length < NGRAM_K + 1) return;
    for (let i = 0; i <= pcs.length - (NGRAM_K + 1); i++) {
      const d0 = (pcs[i + 1] - pcs[i] + MOD) % MOD;
      const d1 = (pcs[i + 2] - pcs[i + 1] + MOD) % MOD;
      const d2 = (pcs[i + 3] - pcs[i + 2] + MOD) % MOD;
      const d3 = (pcs[i + 4] - pcs[i + 3] + MOD) % MOD;
      if (d0 === 0 && d1 === 0 && d2 === 0 && d3 === 0) continue;
      outSet.add(packKey(d0, d1, d2, d3));
    }
  }

  function collapseRepeats(pcs) {
    const out = [];
    for (let i = 0; i < pcs.length; i++) {
      if (!out.length || pcs[i] !== out[out.length - 1]) out.push(pcs[i]);
    }
    return out;
  }

  // Lazy, resumable inverted index over non-exercise library songs.
  let songs = null;
  let songLens = null;
  let postings = null;
  let idfWeights = null;
  let builtCount = 0;
  let buildInFlight = null;

  function initIndexState() {
    if (songs) return;
    songs = (W.library || []).filter(s => s && !s.user && s.category !== '练习' && typeof s.src === 'string');
    songLens = new Uint16Array(songs.length);
    postings = new Array(KEY_SPACE);
    builtCount = 0;
  }

  async function ensureIndex(signal) {
    initIndexState();
    if (builtCount >= songs.length) return true;
    while (builtCount < songs.length) {
      if (signal?.aborted) return false;
      if (buildInFlight) {
        await buildInFlight;
        continue;
      }
      buildInFlight = (async () => {
        const end = Math.min(songs.length, builtCount + BUILD_CHUNK);
        const keys = new Set();
        for (let idx = builtCount; idx < end; idx++) {
          const pcs = extractPcs(songs[idx]);
          if (!pcs || pcs.length < 6) continue;
          songLens[idx] = Math.min(65535, pcs.length);
          keys.clear();
          addNgrams(pcs, keys);
          addNgrams(collapseRepeats(pcs), keys);
          for (const k of keys) {
            let arr = postings[k];
            if (!arr) postings[k] = [idx];
            else arr.push(idx);
          }
        }
        builtCount = end;
        if (builtCount >= songs.length) {
          idfWeights = new Float32Array(KEY_SPACE);
          const n = Math.max(1, songs.length);
          const maxDf = Math.max(30, Math.floor(n * 0.14));
          for (let k = 0; k < KEY_SPACE; k++) {
            const arr = postings[k];
            if (!arr || arr.length > maxDf) continue;
            idfWeights[k] = Math.log(1 + n / (1 + arr.length));
          }
        }
      })();
      try {
        await buildInFlight;
      } finally {
        buildInFlight = null;
      }
      if (builtCount < songs.length) await yieldTurn();
    }
    return !signal?.aborted;
  }

  function cleanEvents(events) {
    if (!Array.isArray(events)) return [];
    const out = [];
    for (let i = 0; i < events.length; i++) {
      const e = events[i];
      if (!e || !Number.isFinite(e.time) || !Number.isFinite(e.m)) continue;
      if (out.length && e.time <= out[out.length - 1].time) continue;
      out.push({ time: e.time, m: Math.round(e.m) });
    }
    return out;
  }

  function windowRichness(win) {
    if (win.length < MIN_NOTES) return -1;
    const span = win[win.length - 1].time - win[0].time;
    if (span < MIN_SPAN) return -1;
    let mask = 0, chg = 0, prevPc = -1;
    for (let i = 0; i < win.length; i++) {
      const pc = ((win[i].m % MOD) + MOD) % MOD;
      mask |= 1 << pc;
      if (prevPc >= 0 && pc !== prevPc) chg++;
      prevPc = pc;
    }
    let pcs = 0;
    for (let x = mask; x; x &= x - 1) pcs++;
    if (pcs < 3 || chg < 5) return -1;
    return chg * (1 + 0.15 * pcs) + Math.min(20, span) * 0.4;
  }

  function selectWindows(events) {
    const t0 = events[0].time, tEnd = events[events.length - 1].time;
    if (tEnd - t0 <= 38) {
      return windowRichness(events) > 0 ? [events] : [];
    }
    const candidates = [];
    const step = 12;
    for (let start = t0; start <= tEnd - MIN_SPAN; start += step) {
      const end = start + 30;
      const win = [];
      for (let i = 0; i < events.length; i++) {
        const t = events[i].time;
        if (t >= start && t <= end) win.push(events[i]);
        else if (t > end) break;
      }
      const r = windowRichness(win);
      if (r > 0) candidates.push({ start, end, win, r });
      if (end >= tEnd) break;
    }
    candidates.sort((a, b) => b.r - a.r);
    const picked = [];
    for (const c of candidates) {
      if (picked.some(p => Math.abs(p.start - c.start) < 15)) continue;
      picked.push(c);
      if (picked.length >= 3) break;
    }
    return picked.map(p => p.win);
  }

  function queryKeys(win) {
    const pcs = win.map(e => ((e.m % MOD) + MOD) % MOD);
    const keys = new Set();
    addNgrams(pcs, keys);
    addNgrams(collapseRepeats(pcs), keys);
    const direct = new Set(keys);
    // Skip-1 n-grams to tolerate isolated wrong or inserted notes
    for (let i = 0; i <= pcs.length - 6; i++) {
      for (let skip = 1; skip <= 3; skip++) {
        const seq = [pcs[i]];
        for (let j = 1; j <= 4; j++) seq.push(pcs[i + j + (j >= skip ? 1 : 0)]);
        const d0 = (seq[1] - seq[0] + MOD) % MOD;
        const d1 = (seq[2] - seq[1] + MOD) % MOD;
        const d2 = (seq[3] - seq[2] + MOD) % MOD;
        const d3 = (seq[4] - seq[3] + MOD) % MOD;
        if (d0 || d1 || d2 || d3) keys.add(packKey(d0, d1, d2, d3));
      }
    }
    return {keys,direct};
  }

  function recallCandidates(windows) {
    const scores = new Float32Array(songs.length);
    for (const win of windows) {
      const {keys,direct} = queryKeys(win);
      for (const k of keys) {
        const w = idfWeights[k]*(direct.has(k)?1:.22);
        if (!w) continue;
        const list = postings[k];
        if (!list) continue;
        for (let i = 0; i < list.length; i++) {
          scores[list[i]] += w;
        }
      }
    }
    const ranked = [];
    for (let i = 0; i < scores.length; i++) {
      if (scores[i] > 0) {
        const norm = scores[i] / Math.pow(Math.max(20, songLens[i]), .22);
        ranked.push({ idx: i, score: norm });
      }
    }
    ranked.sort((a, b) => b.score - a.score);
    if (!ranked.length) return [];
    const topScore = ranked[0].score;
    const out = [];
    for (let i = 0; i < ranked.length && out.length < 18; i++) {
      if (i >= 10 && ranked[i].score < topScore * 0.55) break;
      out.push(ranked[i].idx);
    }
    return out;
  }

  function verifyCandidate(song, windows) {
    let ns, line;
    try {
      ns = W.parse(song.src, song.root, song.meter || '4/4');
      line = W.calibration.scoreLine(song, ns);
    } catch {
      return null;
    }
    if (!line || line.length < MIN_NOTES) return null;

    let best = null;
    for (const win of windows) {
      const found = W.matchTempo(line, win);
      if (!found || !W.calibration.valid(found)) continue;
      if (found.matches < MIN_NOTES || found.span < MIN_SPAN) continue;
      // Require a substantial part of the shorter source. A few common
      // phrases in an otherwise unrelated verse do not identify a song.
      const observed = win.at(-1).time-win[0].time;
      const written = (line.at(-1).beat-line[0].beat)*60/found.bpm;
      if (found.span < Math.min(observed,written)*.45 ||
          found.matches < Math.min(win.length,line.length)*.38) continue;
      const first = line[found.first];
      if (!first) continue;
      const score = found.matches * (1 + Math.min(1, found.span / 30));
      if (!best || score > best.score) {
        best = {
          id: song.id,
          index: first.index,
          matches: found.matches,
          span: found.span,
          bpm: found.bpm,
          score,
        };
      }
    }
    return best;
  }

  async function find(events, { signal } = {}) {
    if (signal?.aborted) return null;
    const clean = cleanEvents(events);
    if (clean.length < MIN_NOTES || clean[clean.length - 1].time - clean[0].time < MIN_SPAN) {
      return null;
    }
    const windows = selectWindows(clean);
    if (!windows.length) return null;

    const ready = await ensureIndex(signal);
    if (!ready || signal?.aborted) return null;

    const candIndices = recallCandidates(windows);
    if (!candIndices.length) return null;

    const verified = [];
    for (let i = 0; i < candIndices.length; i++) {
      if (signal?.aborted) return null;
      const res = verifyCandidate(songs[candIndices[i]], windows);
      if (res) verified.push(res);
      if (i % 4 === 3 && i + 1 < candIndices.length) await yieldTurn();
    }
    if (signal?.aborted || !verified.length) return null;

    verified.sort((a, b) => b.score - a.score || b.matches - a.matches);
    const best = verified[0];
    if (verified.length > 1) {
      const second = verified[1];
      if (second.matches >= best.matches * 0.82 || second.score >= best.score * 0.85) {
        return null;
      }
    }
    return {
      id: best.id,
      index: best.index,
      matches: best.matches,
      span: best.span,
      bpm: best.bpm,
    };
  }

  W.melodySearch = { find };
})();
