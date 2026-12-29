/* Fit out-of-range notes onto a 12-hole C chromatic harmonica by octave shifts only. */
(() => {
  'use strict';
  const W = window.Wind || (window.Wind = {});

  function octaveCandidates(midi, byPitch) {
    if (byPitch[midi]?.length) return [midi];
    const pc = ((midi % 12) + 12) % 12;
    const cands = [];
    for (let m = 60 + pc; m <= 107; m += 12) {
      if (byPitch[m]?.length) cands.push(m);
    }
    return cands.length ? cands : [midi];
  }

  function intervalCost(absDiff) {
    if (absDiff <= 5) return absDiff * 0.4;
    if (absDiff <= 9) return 2.0 + (absDiff - 5) * 1.1;
    return 6.4 + (absDiff - 9) * 2.5 + (absDiff > 12 ? 6.0 : 0);
  }

  function pairCost(prevCand, curCand, prevOrig, curOrig) {
    const dCand = curCand - prevCand;
    const dOrig = curOrig - prevOrig;
    let cost = intervalCost(Math.abs(dCand));
    if (dOrig === 0 && dCand !== 0) cost += 30.0;
    if (dOrig !== 0 && Math.abs(dOrig) <= 9 && dCand * dOrig <= 0) cost += 7.5;
    return cost;
  }

  function solvePhrase(attacks) {
    const m = attacks.length;
    if (!m) return [];
    if (m === 1) {
      const a = attacks[0];
      let best = a.cands[0], bestCost = Math.abs(best - a.origM);
      for (let c = 1; c < a.cands.length; c++) {
        const d = Math.abs(a.cands[c] - a.origM);
        if (d < bestCost) { bestCost = d; best = a.cands[c]; }
      }
      return [best];
    }

    let prevCosts = attacks[0].cands.map(c => 0.05 * Math.abs(c - attacks[0].origM) / 12);
    const back = new Array(m);

    for (let i = 1; i < m; i++) {
      const prev = attacks[i - 1];
      const cur = attacks[i];
      const curCosts = new Array(cur.cands.length);
      const backRow = new Int32Array(cur.cands.length);

      for (let c = 0; c < cur.cands.length; c++) {
        const cc = cur.cands[c];
        const unary = 0.05 * Math.abs(cc - cur.origM) / 12;
        let best = Infinity, bestP = 0;
        for (let p = 0; p < prev.cands.length; p++) {
          const total = prevCosts[p] + pairCost(prev.cands[p], cc, prev.origM, cur.origM) + unary;
          if (total < best - 1e-12) {
            best = total;
            bestP = p;
          }
        }
        curCosts[c] = best;
        backRow[c] = bestP;
      }
      prevCosts = curCosts;
      back[i] = backRow;
    }

    let bestEnd = 0;
    for (let c = 1; c < prevCosts.length; c++) {
      if (prevCosts[c] < prevCosts[bestEnd] - 1e-12) bestEnd = c;
    }
    const chosen = new Array(m);
    for (let i = m - 1, c = bestEnd; i >= 0; i--) {
      chosen[i] = attacks[i].cands[c];
      if (i > 0) c = back[i][c];
    }
    return chosen;
  }

  function plan(notes, highD = false) {
    if (!Array.isArray(notes) || !notes.length) return { pitches: [], changes: [] };
    const { byPitch } = W.holes(!!highD);
    const pitches = new Array(notes.length);
    const changes = [];

    let phrase = [];
    let restLen = 0;

    const flushPhrase = () => {
      if (!phrase.length) return;
      const chosen = solvePhrase(phrase);
      for (let i = 0; i < phrase.length; i++) {
        const a = phrase[i];
        const nextM = chosen[i];
        for (const idx of a.indices) pitches[idx] = nextM;
        if (nextM !== a.origM) changes.push({ index: a.index, from: a.origM, to: nextM });
      }
      phrase = [];
    };

    for (let i = 0; i < notes.length; i++) {
      const n = notes[i];
      if (!n || n.m == null) {
        pitches[i] = null;
        restLen += Number.isFinite(n?.len) ? n.len : 0;
        if (restLen >= 2) flushPhrase();
        continue;
      }
      restLen = 0;
      if (n.hold) continue;
      const indices = [i];
      for (let j = i + 1; j < notes.length && notes[j]?.hold; j++) indices.push(j);
      phrase.push({
        index: i,
        origM: n.m,
        cands: octaveCandidates(n.m, byPitch),
        indices,
      });
    }
    flushPhrase();

    return { pitches, changes };
  }

  W.octaveFit = { plan };
})();
