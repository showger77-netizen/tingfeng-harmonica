"""Independent fixed-seed synthetic holdout benchmark for Wind.audio.extract (mix/solo/low)."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser_lab import lab, OUT


SYNTH_SUITE = r"""
(() => {
  const SR = 22050;
  function mulberry32(seed) {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function addReedNote(buf, m, start, dur, amp, rng, opts = {}) {
    const a = Math.max(0, Math.round(start * SR));
    const b = Math.min(buf.length, Math.round((start + dur) * SR));
    const vibHz = opts.vibHz ?? (5.2 + rng() * 0.8);
    const vibDepth = opts.vibDepth ?? 0.0;
    const detune = opts.detune ?? 0.0;
    const dip = opts.dipStart ?? false;
    let phase = rng() * Math.PI * 2;
    for (let i = a; i < b; i++) {
      const t = (i - a) / SR;
      const midi = m + detune + vibDepth * Math.sin(2 * Math.PI * vibHz * t);
      const f = 440 * 2 ** ((midi - 69) / 12);
      phase += 2 * Math.PI * f / SR;
      const attack = dip && t < 0.022 ? 0.55 + 0.45 * (t / 0.022) : Math.min(1, t / 0.018);
      const release = Math.min(1, (dur - t) / 0.022);
      const am = vibDepth > 0 ? 1 - 0.07 * Math.sin(2 * Math.PI * vibHz * t) : 1;
      const wave = 0.72 * Math.sin(phase) + 0.24 * Math.sin(2 * phase) + 0.11 * Math.sin(3 * phase);
      buf[i] += amp * attack * release * am * wave;
    }
  }

  function addPianoNote(buf, m, start, dur, amp, rng) {
    const a = Math.max(0, Math.round(start * SR));
    const b = Math.min(buf.length, Math.round((start + dur) * SR));
    const f = 440 * 2 ** ((m - 69) / 12);
    let phase = rng() * Math.PI * 2;
    for (let i = a; i < b; i++) {
      const t = (i - a) / SR;
      phase += 2 * Math.PI * f / SR;
      const env = Math.min(1, t / 0.008) * Math.exp(-t * 3.2);
      buf[i] += amp * env * (0.8 * Math.sin(phase) + 0.22 * Math.sin(2 * phase));
    }
  }

  function addRoomEcho(buf, taps = [[0.035, 0.16], [0.075, 0.08]]) {
    const src = buf.slice();
    for (const [delaySec, gain] of taps) {
      const d = Math.round(delaySec * SR);
      for (let i = d; i < buf.length; i++) buf[i] += src[i - d] * gain;
    }
  }

  function addNoiseAndClamp(buf, rng, noiseAmp = 0.0012) {
    for (let i = 0; i < buf.length; i++) {
      buf[i] = Math.max(-0.99, Math.min(0.99, buf[i] + (rng() * 2 - 1) * noiseAmp));
    }
  }

  function buildHoldout() {
    const rng = mulberry32(20261228);
    const cases = [];

    function makeSeg(id, mode, totalSec, buildFn) {
      const pcm = new Float32Array(Math.round(totalSec * SR));
      const truth = [];
      const lead = (m, start, dur, amp = 0.26, opts = {}) => {
        truth.push({ m, start: +start.toFixed(4), end: +(start + dur).toFixed(4) });
        addReedNote(pcm, m, start, dur, amp, rng, opts);
      };
      const chord = (ms, start, dur, amp = 0.07) => {
        for (const m of ms) addPianoNote(pcm, m, start, dur, amp, rng);
      };
      buildFn({ pcm, lead, chord, rng });
      addNoiseAndClamp(pcm, rng);
      cases.push({ id, mode, duration: totalSec, truth, pcm });
    }

    // 1. mix: scale + block chords + light echo
    makeSeg("mix_01_scale_chords", "mix", 4.8, ({ pcm, lead, chord }) => {
      const seq = [60, 62, 64, 65, 67, 65, 64, 62, 60];
      seq.forEach((m, i) => lead(m, 0.2 + i * 0.45, 0.38, 0.26));
      [[48, 52, 55], [53, 57, 60], [55, 59, 62], [48, 52, 55]].forEach((c, i) => chord(c, 0.2 + i * 1.0, 0.95, 0.075));
      addRoomEcho(pcm);
    });

    // 2. mix: rolling bass + rest gap
    makeSeg("mix_02_rolling_bass", "mix", 5.0, ({ pcm, lead, chord }) => {
      const mel = [[67, 0.2, 0.42], [69, 0.65, 0.42], [71, 1.1, 0.42], [72, 1.55, 0.65], [71, 2.75, 0.42], [69, 3.2, 0.42], [67, 3.65, 0.85]];
      for (const [m, s, d] of mel) lead(m, s, d, 0.25);
      const bass = [43, 50, 55, 50, 48, 55, 60, 55, 43, 50, 55, 50, 43, 50, 55, 43];
      bass.forEach((m, i) => chord([m], 0.15 + i * 0.28, 0.26, 0.085));
    });

    // 3. mix: true octave-down leaps
    makeSeg("mix_03_octave_drop", "mix", 4.8, ({ pcm, lead, chord }) => {
      const mel = [[84, 0.2, 0.45], [72, 0.7, 0.45], [79, 1.25, 0.45], [67, 1.75, 0.55], [76, 2.45, 0.45], [64, 2.95, 0.55], [72, 3.65, 0.75]];
      for (const [m, s, d] of mel) lead(m, s, d, 0.27);
      [[48, 55], [43, 50], [40, 47], [48, 55]].forEach((c, i) => chord(c, 0.2 + i * 1.1, 1.0, 0.07));
    });

    // 4. mix: natural vibrato + dynamic swells
    makeSeg("mix_04_vibrato_dynamics", "mix", 5.2, ({ pcm, lead, chord }) => {
      lead(72, 0.2, 0.95, 0.18, { vibDepth: 0.22, detune: 0.15 });
      lead(74, 1.25, 0.85, 0.30, { vibDepth: 0.20 });
      lead(76, 2.25, 0.95, 0.15, { vibDepth: 0.24, detune: -0.12 });
      lead(72, 3.55, 1.10, 0.26, { vibDepth: 0.18 });
      [[48, 52, 55], [50, 53, 57], [52, 55, 59], [48, 52, 55]].forEach((c, i) => chord(c, 0.2 + i * 1.15, 1.05, 0.065));
    });

    // 5. mix: same-note tonguing + rests
    makeSeg("mix_05_tonguing_rests", "mix", 5.0, ({ pcm, lead, chord }) => {
      lead(76, 0.20, 0.24, 0.26);
      lead(76, 0.45, 0.24, 0.26, { dipStart: true });
      lead(76, 0.70, 0.36, 0.26, { dipStart: true });
      // rest 1.06 .. 1.60
      lead(79, 1.60, 0.25, 0.26);
      lead(79, 1.86, 0.25, 0.26, { dipStart: true });
      lead(79, 2.12, 0.40, 0.26, { dipStart: true });
      // rest 2.52 .. 3.10
      lead(72, 3.10, 0.55, 0.24);
      lead(74, 3.70, 0.70, 0.24);
      [[52, 55, 59], [55, 59, 62], [48, 52, 55]].forEach((c, i) => chord(c, 0.2 + i * 1.4, 1.2, 0.065));
    });

    // 6. mix: chromatic passing tones + echo
    makeSeg("mix_06_echo_chromatic", "mix", 4.8, ({ pcm, lead, chord }) => {
      const seq = [72, 73, 74, 75, 76, 75, 74, 72];
      seq.forEach((m, i) => lead(m, 0.25 + i * 0.48, 0.42, 0.25));
      [[48, 55], [52, 59], [48, 55]].forEach((c, i) => chord(c, 0.25 + i * 1.4, 1.3, 0.065));
      addRoomEcho(pcm, [[0.04, 0.18], [0.085, 0.09]]);
    });

    // 7. solo: tonguing + vibrato + octave drop + rest
    makeSeg("solo_07_tonguing_vibrato", "solo", 5.0, ({ pcm, lead }) => {
      lead(69, 0.20, 0.22, 0.26);
      lead(69, 0.43, 0.22, 0.26, { dipStart: true });
      lead(69, 0.66, 0.22, 0.26, { dipStart: true });
      lead(69, 0.89, 0.45, 0.26, { dipStart: true, vibDepth: 0.20 });
      // rest 1.34 .. 1.85
      lead(81, 1.85, 0.65, 0.26, { vibDepth: 0.22, detune: 0.24 });
      lead(69, 2.65, 0.85, 0.26, { vibDepth: 0.18 });
      lead(71, 3.65, 0.80, 0.25);
      addRoomEcho(pcm);
    });

    // 8. solo: short loud transient followed by quiet phrase + scale
    makeSeg("solo_08_transient_dynamics", "solo", 4.8, ({ pcm, lead }) => {
      for (let i = 0; i < Math.round(0.025 * SR); i++) {
        pcm[i + Math.round(0.08 * SR)] = 0.92 * Math.sin(2 * Math.PI * 580 * (i / SR));
      }
      lead(72, 0.25, 0.48, 0.020);
      lead(74, 0.80, 0.48, 0.022);
      lead(76, 1.35, 0.55, 0.024);
      lead(79, 2.25, 0.45, 0.24);
      lead(77, 2.75, 0.45, 0.24);
      lead(76, 3.25, 0.45, 0.24);
      lead(72, 3.75, 0.70, 0.22);
      addRoomEcho(pcm, [[0.03, 0.12]]);
    });

    // 9. low: lower-register melody + upper accompaniment + rests
    makeSeg("low_09_lower_register", "low", 5.0, ({ pcm, lead, chord }) => {
      const mel = [[60, 0.2, 0.5], [64, 0.75, 0.5], [67, 1.3, 0.65], [65, 2.35, 0.5], [62, 2.9, 0.5], [60, 3.45, 0.95]];
      for (const [m, s, d] of mel) lead(m, s, d, 0.26);
      [[72, 76], [74, 77], [72, 76]].forEach((c, i) => chord(c, 0.2 + i * 1.4, 1.1, 0.06));
    });

    // 10. low: mid-low melody + rolling low bass + echo
    makeSeg("low_10_bass_separation", "low", 5.2, ({ pcm, lead, chord }) => {
      const mel = [[62, 0.2, 0.55], [65, 0.8, 0.55], [69, 1.4, 0.70], [67, 2.45, 0.55], [64, 3.05, 0.55], [62, 3.65, 0.95]];
      for (const [m, s, d] of mel) lead(m, s, d, 0.24);
      const bass = [38, 45, 50, 45, 38, 45, 50, 45, 43, 50, 55, 50, 38, 45, 50, 38];
      bass.forEach((m, i) => chord([m], 0.15 + i * 0.29, 0.27, 0.075));
      addRoomEcho(pcm);
    });

    return cases;
  }

  window.runHoldoutCases = async () => {
    const cases = buildHoldout();
    const out = [];
    for (const c of cases) {
      let notes = [], error = null;
      try {
        notes = await Wind.audio.extract(c.pcm, { mode: c.mode });
      } catch (e) {
        notes = [];
        error = e?.message || String(e);
      }
      out.push({
        id: c.id,
        mode: c.mode,
        duration: c.duration,
        truth: c.truth,
        preds: notes.map(n => ({ m: n.m, start: +n.start.toFixed(4), end: +n.end.toFixed(4) })),
        error,
      });
    }
    return out;
  };
})();
"""


def levenshtein(a, b):
    n, m = len(a), len(b)
    dp = list(range(m + 1))
    for i in range(1, n + 1):
        prev = dp[0]
        dp[0] = i
        for j in range(1, m + 1):
            cur = dp[j]
            cost = 0 if a[i - 1] == b[j - 1] else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + cost)
            prev = cur
    return dp[m]


def match_onsets(truth, preds, tol=0.050):
    candidates = []
    for ti, t in enumerate(truth):
        for pi, p in enumerate(preds):
            if t["m"] == p["m"]:
                dt = abs(p["start"] - t["start"])
                if dt <= tol:
                    candidates.append((dt, ti, pi))
    candidates.sort()
    used_t, used_p = set(), set()
    matched = 0
    for _, ti, pi in candidates:
        if ti in used_t or pi in used_p:
            continue
        used_t.add(ti)
        used_p.add(pi)
        matched += 1
    return matched


def main():
    is_old = "old" in sys.argv
    out_path = OUT / ("ag-holdout-old.json" if is_old else "ag-holdout.json")

    with lab(1024, 720) as page:
        page.evaluate(SYNTH_SUITE)
        raw_cases = page.evaluate("window.runHoldoutCases()")

    segments = []
    tot_truth = tot_pred = tot_matched = tot_edit = 0

    for c in raw_cases:
        truth, preds = c["truth"], c["preds"]
        edit = levenshtein([t["m"] for t in truth], [p["m"] for p in preds])
        matched = match_onsets(truth, preds, 0.050)
        n_t, n_p = len(truth), len(preds)
        prec = matched / n_p if n_p else 0.0
        rec = matched / n_t if n_t else 0.0

        tot_truth += n_t
        tot_pred += n_p
        tot_matched += matched
        tot_edit += edit

        segments.append({
            "id": c["id"],
            "mode": c["mode"],
            "truth_count": n_t,
            "pred_count": n_p,
            "edit_distance": edit,
            "onset_matched": matched,
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "error": c["error"],
        })

    overall = {
        "truth_count": tot_truth,
        "pred_count": tot_pred,
        "edit_distance": tot_edit,
        "onset_matched": tot_matched,
        "precision": round(tot_matched / tot_pred, 4) if tot_pred else 0.0,
        "recall": round(tot_matched / tot_truth, 4) if tot_truth else 0.0,
        "pitch_error_rate": round(tot_edit / tot_truth, 4) if tot_truth else 0.0,
    }

    report = {"overall": overall, "segments": segments}
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8")
    print("AG_HOLDOUT", out_path.name, json.dumps(overall, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
