/* Sparse melody/time alignment. Adapted from Antigravity's independent
   implementation. No upload, filename, artist or guessed tempo is used. */
(() => {
  'use strict';
  // Verify residuals, two-sided coverage, coherence and local slopes before
  // presenting a match. An unrelated song may share a few familiar figures.
  function acceptTempo(ps, S, A, f2) {
    if (!Array.isArray(ps) || !Array.isArray(S) || !Array.isArray(A) || !f2) return false;
    if ((ps.length & 1) || ps.length < 12) return false;
    const spb = f2.spb, off = f2.off;
    if (!Number.isFinite(spb) || !Number.isFinite(off) || spb <= 0) return false;
    const bpm = 60 / spb;
    if (bpm < 30 - 1e-9 || bpm > 240 + 1e-9) return false;

    const m = ps.length >> 1, last = ps.length - 1;
    const minM = Math.max(6, Math.min(10, Math.ceil(A.length * 0.2)));
    if (m < minM || ps[0] < 0 || ps[1] < 0 || ps[last - 1] >= S.length || ps[last] >= A.length) return false;

    const span = A[ps[last]].x - A[ps[1]].x, bSpan = S[ps[last - 1]].x - S[ps[0]].x;
    if (span < 1.5 || bSpan < 3) return false;

    const shift = (A[ps[1]].pc - S[ps[0]].pc + 12) % 12;
    const err = new Array(m), absErr = new Array(m);
    let err2 = 0, step2 = 0, mask = 0, intMask = 0, chg = 0;
    let adj1 = 0, adjNear = 0, run = 1, maxRun = 1, nearRun = 1, maxNearRun = 1, maxSkip = 0;
    let unmatchedDt = 0, maxUnmatchedDt = 0;
    const bigrams = new Set();

    for (let k = 0; k < m; k++) {
      const si = ps[k * 2], ai = ps[k * 2 + 1];
      if (k > 0 && (si <= ps[k * 2 - 2] || ai <= ps[k * 2 - 1])) return false;
      if ((A[ai].pc - S[si].pc + 12) % 12 !== shift) return false;
      const e = off + S[si].x * spb - A[ai].x;
      err[k] = e; absErr[k] = Math.abs(e); err2 += e * e;
      mask |= 1 << S[si].pc;

      if (k > 0) {
        const psi = ps[k * 2 - 2], pai = ps[k * 2 - 1];
        const de = e - err[k - 1];
        step2 += de * de;
        const dpc = (S[si].pc - S[psi].pc + 12) % 12;
        if (dpc) { chg++; intMask |= 1 << dpc; }
        const db = S[si].x - S[psi].x, dt = A[ai].x - A[pai].x;
        if (db <= 0 || dt <= 0) return false;
        const qDb = Math.max(-6, Math.min(6, Math.round(Math.log2(db) * 2)));
        bigrams.add((dpc << 4) | (qDb + 6));

        const ds = si - psi;
        let da = ai - pai;
        // When the score explicitly rests, a piano fill may emerge as the
        // loudest melody. Only ignore detected onsets inside that rest, with
        // solid evidence on both sides. Never skip a written attack here.
        const stop=S[psi].end;
        const anchors=m>=28&&m>=.9*S.length?3:4;
        if(ds===1&&da>1&&m>=18&&k>=anchors&&m-k>=anchors&&stop>S[psi].x&&(S[si].x-stop)*spb>=.65){
          const from=off+stop*spb-.045,to=off+S[si].x*spb-.055;
          for(let j=pai+1;j<ai;j++)if(A[j].x>=from&&A[j].x<to)da--;
        }
        if (ds === 1 && da === 1) { adj1++; if (++run > maxRun) maxRun = run; } else run = 1;
        if (ds <= 2 && da <= 2 && ds + da <= 3) { adjNear++; if (++nearRun > maxNearRun) maxNearRun = nearRun; } else nearRun = 1;
        const skip = Math.max(ds - 1, da - 1);
        if (skip > maxSkip) maxSkip = skip;
        if (ds > 1 || da > 1) { unmatchedDt += dt; if (dt > maxUnmatchedDt) maxUnmatchedDt = dt; }
      }
    }

    // 1. 起音误差：绝对封顶 65ms + 相对拍长 + 中位、峰值和相邻步差约束
    const maxRmse = Math.min(0.065, Math.max(0.032, 0.085 * spb));
    const rmse = Math.sqrt(err2 / m), stepRmse = Math.sqrt(step2 / (m - 1));
    const sorted = absErr.slice().sort((a, b) => a - b);
    const medErr = m & 1 ? sorted[m >> 1] : (sorted[(m >> 1) - 1] + sorted[m >> 1]) * 0.5;
    if (rmse > maxRmse || medErr > maxRmse * 0.85) return false;
    if (sorted[m - 1] > Math.min(0.145, Math.max(0.08, maxRmse * 2.5)) || stepRmse > maxRmse * 1.55) return false;

    // 2. 双向遗漏、局部连贯性与未匹配时间空洞分布（真实休止 ds===1&&da===1 不算空洞）
    const sCov = m / (ps[last - 1] - ps[0] + 1), aCov = m / (ps[last] - ps[1] + 1);
    const cov = (2 * m) / (ps[last - 1] - ps[0] + ps[last] - ps[1] + 2);
    const adj1Rate = adj1 / (m - 1), adjNearRate = adjNear / (m - 1);
    // A common six-second fragment in the middle of two long, otherwise
    // unrelated lines isn't sufficient evidence for retiming a whole song.
    if (m <= 16 && (m < .36 * Math.min(S.length,A.length) || cov < .72 || adj1Rate < .5)) return false;
    if (sCov < (m <= 16 ? 0.55 : 0.48) || aCov < (m <= 16 ? 0.55 : 0.48) || cov < (m <= 16 ? 0.64 : 0.56)) return false;
    if (adj1Rate < (m <= 16 ? 0.38 : 0.30) || adjNearRate < 0.70) return false;
    if (maxRun < 3 && !(maxNearRun >= Math.min(m, 7) && cov >= 0.72)) return false;
    if (maxSkip > Math.min(5, Math.max(3, Math.floor(m * 0.25)))) return false;
    if (maxUnmatchedDt > span * 0.45 || unmatchedDt > span * 0.55) return false;

    // 3. 旋律信息量：简单套路短句须满足高覆盖、高连贯与低误差才放行
    let pcs = 0, ints = 0;
    for (let x = mask; x; x &= x - 1) pcs++;
    for (let x = intMask; x; x &= x - 1) ints++;
    if (pcs < 3 || chg < 4 || ints < 2 || bigrams.size < 4) return false;
    // A repeated-note hook alone is weak evidence. A long verse with
    // dozens of independently timed changes can still identify the tempo.
    if (m >= 10 && chg / (m - 1) < 0.35 &&
        !(chg>=12 && pcs>=4 && ints>=3 && span>=12 && cov>=.82 && adj1Rate>=.65 && rmse<.033)) return false;
    if (m >= 17 && m < .30*Math.min(S.length,A.length) && span<10 && pcs<=3) return false;
    if (m <= 16 && (pcs < 4 || ints < 3 || bigrams.size < 5)) {
      if (cov < 0.80 || adj1Rate < 0.60 || rmse > Math.min(0.035, maxRmse * 0.75)) return false;
    }

    // 4. 斜率稳定性：去 2 最差残差点重拟合 + 前后半段独立斜率一致性（检查滑移与端点误配）
    const fitRange = (from, to, sk1, sk2) => {
      let cnt = 0, sb = 0, st = 0, num = 0, den = 0;
      for (let k = from; k <= to; k++) {
        if (k === sk1 || k === sk2) continue;
        sb += S[ps[k * 2]].x; st += A[ps[k * 2 + 1]].x; cnt++;
      }
      if (cnt < 3) return null;
      const mb = sb / cnt, mt = st / cnt;
      for (let k = from; k <= to; k++) {
        if (k === sk1 || k === sk2) continue;
        const db = S[ps[k * 2]].x - mb;
        num += db * (A[ps[k * 2 + 1]].x - mt); den += db * db;
      }
      return den > 1e-9 ? num / den : null;
    };
    if (m >= 8) {
      let w1 = -1, w2 = -1;
      for (let k = 0; k < m; k++) {
        if (w1 < 0 || absErr[k] > absErr[w1]) { w2 = w1; w1 = k; }
        else if (w2 < 0 || absErr[k] > absErr[w2]) w2 = k;
      }
      const spbTrim = fitRange(0, m - 1, w1, w2);
      if (!spbTrim || Math.abs(spbTrim - spb) / spb > Math.min(0.025, 0.012 + 0.025 / span)) return false;

      const half = m >> 1;
      const minHalf = Math.min(A[ps[(half - 1) * 2 + 1]].x - A[ps[1]].x, A[ps[last]].x - A[ps[half * 2 + 1]].x);
      if (minHalf >= 0.8) {
        const spbL = fitRange(0, half - 1, -1, -1), spbR = fitRange(half, m - 1, -1, -1);
        const halfTol = Math.min(0.036, 0.015 + 0.04 / minHalf);
        if (!spbL || !spbR) return false;
        if (Math.abs(spbL - spb) / spb > halfTol || Math.abs(spbR - spb) / spb > halfTol) return false;
        if (Math.abs(spbL - spbR) / spb > halfTol * 1.35) return false;
        // 前后两半同向偏离全局斜率（典型中段错拍滑移特征）
        if ((spbL - spb) * (spbR - spb) > 0 && Math.abs((spbL + spbR) * 0.5 - spb) / spb > Math.min(0.025, 0.01 + 0.028 / minHalf)) return false;
      }
    }
    return true;
  }
  function matchTempo(score, audio) {
    if (!Array.isArray(score) || !Array.isArray(audio)) return null;
    const clean = (arr, k) => {
      const out = [];
      for (const x of arr) {
        if (x && Number.isFinite(x[k]) && Number.isFinite(x.m) && (!out.length || x[k] > out[out.length - 1].x)) {
          out.push({ x: x[k], end:k==='beat'&&Number.isFinite(x.end)?x.end:0, pc: ((Math.round(x.m) % 12) + 12) % 12 });
        }
      }
      return out;
    };
    const S = clean(score, 'beat'), A = clean(audio, 'time');
    if (S.length < 6 || A.length < 6) return null;

    const qR = (r) => Math.max(-9, Math.min(9, Math.round(Math.log2(r) * 3))) + 9;
    const key = (d1, d2, q) => ((d1 * 12 + d2) << 5) | q;
    const each3 = (n, fn) => {
      for (let i = 0; i < n - 2; i++) {
        fn(i, i + 1, i + 2);
        if (i + 3 < n) { fn(i, i + 1, i + 3); fn(i, i + 2, i + 3); }
      }
    };
    const buckets = new Map();
    each3(S.length, (i0, i1, i2) => {
      const d1 = (S[i1].pc - S[i0].pc + 12) % 12, d2 = (S[i2].pc - S[i1].pc + 12) % 12;
      if (!d1 && !d2) return;
      const k = key(d1, d2, qR((S[i2].x - S[i1].x) / (S[i1].x - S[i0].x)));
      const b = buckets.get(k);
      b ? b.push(i0, i1, i2) : buckets.set(k, [i0, i1, i2]);
    });

    const tMid = (A[0].x + A[A.length - 1].x) * 0.5, votes = new Map();
    each3(A.length, (a0, a1, a2) => {
      const d1 = (A[a1].pc - A[a0].pc + 12) % 12, d2 = (A[a2].pc - A[a1].pc + 12) % 12;
      if (!d1 && !d2) return;
      const dt1 = A[a1].x - A[a0].x, q0 = qR((A[a2].x - A[a1].x) / dt1);
      for (let q = Math.max(0, q0 - 1); q <= Math.min(18, q0 + 1); q++) {
        const list = buckets.get(key(d1, d2, q));
        if (!list) continue;
        const step = list.length > 192 ? Math.ceil(list.length / 192) * 3 : 3;
        for (let p = 0; p < list.length; p += step) {
          const s0 = list[p], s1 = list[p + 1], s2 = list[p + 2];
          const spb = (A[a2].x - A[a0].x) / (S[s2].x - S[s0].x);
          if (spb < 0.23 || spb > 2.15) continue;
          const r = dt1 / (spb * (S[s1].x - S[s0].x));
          if (r < 0.72 || r > 1.38) continue;
          const shift = (A[a0].pc - S[s0].pc + 12) % 12, bMid = S[s0].x + (tMid - A[a0].x) / spb;
          // Two similar figures one beat apart must not be averaged into a
          // fictitious upbeat. Preserve the anchor covariance as well as the
          // local rate estimates, which are noisy on short figures.
          const hk = `${shift}|${Math.round(Math.log2(spb) * 24)}|${Math.round(bMid)}`;
          let v = votes.get(hk);
          if (!v) votes.set(hk, (v = { n: 0, spb: 0, bMid: 0, shift, b:0, t:0, bb:0, bt:0 }));
          v.n++; v.spb += spb; v.bMid += bMid;
          const b=S[s1].x,t=A[a1].x;
          v.b+=b;v.t+=t;v.bb+=b*b;v.bt+=b*t;
        }
      }
    });
    if (!votes.size) return null;

    const matchOnce = (shift, spb, off, tol) => {
      let lo = 0, hi = S.length, t0 = A[0].x - tol;
      while (lo < hi) { const m = (lo + hi) >> 1; off + S[m].x * spb < t0 ? (lo = m + 1) : (hi = m); }
      const ps = [];
      for (let ai = 0, sp = lo, lastS = -1; ai < A.length; ai++) {
        const at = A[ai].x, apc = A[ai].pc;
        while (sp < S.length && off + S[sp].x * spb < at - tol) sp++;
        let bj = -1, be = tol + 1;
        for (let j = Math.max(sp, lastS + 1); j < S.length; j++) {
          const dt = off + S[j].x * spb - at;
          if (dt > tol) break;
          if ((apc - S[j].pc + 12) % 12 === shift && Math.abs(dt) < be) { be = Math.abs(dt); bj = j; }
        }
        if (bj >= 0) { ps.push(bj, ai); lastS = bj; }
      }
      return ps;
    };
    const fit = (ps) => {
      let k = ps.length >> 1, sb = 0, st = 0, num = 0, den = 0;
      for (let i = 0; i < ps.length; i += 2) { sb += S[ps[i]].x; st += A[ps[i + 1]].x; }
      const mb = sb / k, mt = st / k;
      for (let i = 0; i < ps.length; i += 2) { const db = S[ps[i]].x - mb; num += db * (A[ps[i + 1]].x - mt); den += db * db; }
      return den > 1e-9 ? { spb: num / den, off: mt - (num / den) * mb } : null;
    };

    const minM = Math.max(6, Math.min(10, Math.ceil(A.length * 0.2))), cands = [];
    for (const v of [...votes.values()].sort((a, b) => b.n - a.n).slice(0, 24)) {
      let spb = v.spb / v.n, off = tMid - (v.bMid / v.n) * spb;
      const varB=v.bb-v.b*v.b/v.n;
      if(v.n>=3&&varB>v.n*2){
        const gradient=(v.bt-v.b*v.t/v.n)/varB;
        if(Math.abs(gradient/spb-1)<.04){
          spb=gradient;off=(v.t-gradient*v.b)/v.n;
        }
      }
      // Refit on progressively tighter windows. Freeze the alignment only
      // after the last pass, rather than trusting an initial local offset.
      let ps,f2;
      for(const factor of [.39,.23,.14,.105]){
        const tol=Math.max(.059,Math.min(.26,spb*factor));
        ps=matchOnce(v.shift,spb,off,tol);
        f2=ps.length>=minM*2?fit(ps):null;
        if(!f2||f2.spb<.23||f2.spb>2.15){f2=null;break;}
        spb=f2.spb;off=f2.off;
      }
      if (!f2) continue;
      // An incidental note in the intro can land on the projected grid but
      // lie far from every other match. Remove isolated bookends before
      // testing coverage. Gaps in the middle still count against the match.
      const gap=i=>Math.max(ps[i+2]-ps[i],ps[i+3]-ps[i+1]);
      let a=0,b=ps.length-2;
      while(a<4&&b-a>=2*minM&&gap(a)>4)a+=2;
      while(b>=ps.length-6&&b-a>=2*minM&&gap(b-2)>4)b-=2;
      if(a||b+2<ps.length){
        ps=ps.slice(a,b+2);f2=fit(ps);if(!f2)continue;
      }
      const matches=ps.length>>1,last=ps.length-1;
      const bpm = 60 / f2.spb, span = A[ps[last]].x - A[ps[1]].x, bSpan = S[ps[last - 1]].x - S[ps[0]].x;
      if (bpm < 30 - 1e-9 || bpm > 240 + 1e-9 || span < 1.5 || bSpan < 3) continue;
      let mask = 0, chg = 0, err2 = 0, pcs = 0;
      for (let i = 0; i < ps.length; i += 2) {
        const pc = S[ps[i]].pc, d = f2.off + S[ps[i]].x * f2.spb - A[ps[i + 1]].x;
        mask |= 1 << pc; if (i && pc !== S[ps[i - 2]].pc) chg++; err2 += d * d;
      }
      for (let m = mask; m; m &= m - 1) pcs++;
      const rmse = Math.sqrt(err2 / matches), cov = (2 * matches) / (ps[last - 1] - ps[0] + ps[last] - ps[1] + 2);
      if (pcs < 3 || chg < 4 || cov < (matches < 8 ? 0.65 : 0.52) || rmse > Math.max(0.05, 0.14 * f2.spb)) continue;
      const sc = matches * cov * (1 - Math.min(0.5, rmse / (0.25 * f2.spb)));
      if (!cands.some((c) => c.shift === v.shift && Math.abs(c.bpm - bpm) / bpm <= 0.03 && Math.abs(c.offset - f2.off) <= 0.5 && c.sc >= sc)) {
        cands.push({ bpm, shift: v.shift, offset: f2.off, matches, span, sc, ps, f2 });
      }
    }
    if (!cands.length) return null;
    cands.sort((a, b) => b.sc - a.sc || b.offset - a.offset);
    const best = cands[0];
    // Reject the result if the strongest alignment fails. Falling back to
    // a weaker duplicate chorus can pick up a different transposition.
    if(!acceptTempo(best.ps,S,A,best.f2))return null;
    const gap=c=>Math.abs(c.bpm-best.bpm)/Math.min(c.bpm,best.bpm);
    // Two verses may start identically but have different recorded pacing.
    // Only discount a shorter occurrence if it matches exactly the prefix
    // and the longer take continues, without a single skipped attack, to
    // the end of the input. Equally complete interpretations stay ambiguous.
    function shorterVerse(c){
      const p=best.ps,q=c.ps;
      if(c.shift!==best.shift||p[1]!==q[1]||gap(c)>.10||
          best.matches<24||best.matches-c.matches<4||c.matches>.9*best.matches||
          best.span-c.span<2||p.at(-1)!==A.length-1)return false;
      if(p.at(-2)-p[0]+1!==best.matches||p.at(-1)-p[1]+1!==best.matches||
          q.at(-2)-q[0]+1!==c.matches||q.at(-1)-q[1]+1!==c.matches)return false;
      const extra=new Set();
      for(let i=q.length+1;i<p.length;i+=2)extra.add(A[p[i]].pc);
      return extra.size>=3;
    }
    const peers=cands.slice(1).filter(c=>c.sc>=best.sc*.8&&!shorterVerse(c));
    if(peers.some(c=>gap(c)>.04))return null;
    // A single piano pickup can make a later refrain score marginally
    // higher than the identical opening. Prefer the complete opening only
    // if its independently validated clock agrees with the best alignment.
    const chosen=best.ps[0]>0&&best.matches>=24&&peers.find(c=>
      c.ps[0]===0 && c.shift===best.shift && c.sc>=best.sc*.98 && gap(c)<.005 &&
      c.matches>=best.matches-1 && Math.abs(c.ps[1]-best.ps[1])<=1 && c.offset>=-.05 &&
      acceptTempo(c.ps,S,A,c.f2))||best;
    const result={bpm:chosen.bpm,shift:chosen.shift,offset:chosen.offset,matches:chosen.matches,span:chosen.span,first:chosen.ps[0]};
    if(!peers.some(c=>c.shift!==best.shift))return result;

    // A repeated chorus may modulate. Accept its tempo only if each competing
    // transposition has a full, disjoint copy of the same timed phrase. The
    // pitch-class test in acceptTempo already checks every matched interval.
    if(best.matches<18 || best.span<8 || peers.some(c=>gap(c)>.005))return null;
    const exactRepeat=c=>{
      if(c.matches!==best.matches || c.sc<best.sc*.98 || !acceptTempo(c.ps,S,A,c.f2))return false;
      const p=best.ps,q=c.ps;
      if(p[0]<=q[q.length-2] && q[0]<=p[p.length-2])return false;
      const delta=S[q[0]].x-S[p[0]].x;
      for(let i=0;i<p.length;i+=2){
        if(q[i+1]!==p[i+1] || Math.abs(S[q[i]].x-S[p[i]].x-delta)*best.f2.spb>.01)return false;
      }
      return true;
    };
    const shifts=new Set([best.shift]);
    for(const c of peers)if(!shifts.has(c.shift)&&exactRepeat(c))shifts.add(c.shift);
    if(peers.some(c=>!shifts.has(c.shift)))return null;
    return {...result,shift:null,possibleShifts:[...shifts]};
  }
  window.Wind.matchTempo=matchTempo;
})();
