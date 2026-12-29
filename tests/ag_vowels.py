"""Independent fixed-seed blind benchmark for vocal/vowel humming scales & exercises."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ag_holdout import levenshtein, match_onsets
from browser_lab import lab, OUT


SYNTH_VOWELS = r"""
(() => {
  const SR = 22050;
  const VOWELS = {
    a: [[730, 90, 1.0], [1090, 110, 0.72], [2440, 160, 0.28]],
    e: [[530, 80, 1.0], [1840, 120, 0.58], [2480, 160, 0.30]],
    i: [[270, 65, 1.0], [2290, 130, 0.52], [3010, 180, 0.24]],
    o: [[570, 85, 1.0], [840, 95, 0.65], [2410, 150, 0.20]],
    u: [[300, 70, 1.0], [870, 95, 0.45], [2240, 150, 0.16]],
    m: [[280, 75, 1.0], [950, 110, 0.32], [2200, 170, 0.12]],
  };

  function mulberry32(seed) {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function biquadCoeffs(f, bw) {
    const r = Math.exp(-Math.PI * bw / SR);
    const w = 2 * Math.PI * f / SR;
    return [1 - r, -2 * r * Math.cos(w), r * r];
  }

  function addVowelNote(buf, m, start, dur, amp, rng, opts = {}) {
    const a = Math.max(0, Math.round(start * SR));
    const b = Math.min(buf.length, Math.round((start + dur) * SR));
    const v1 = VOWELS[opts.vowel || 'a'];
    const v2 = VOWELS[opts.vowelEnd || opts.vowel || 'a'];
    const vibHz = opts.vibHz ?? (5.0 + rng() * 1.1);
    const vibDepth = opts.vibDepth ?? 0.14;
    const scoop = opts.scoop ?? -0.55;
    const scoopSec = opts.scoopSec ?? 0.045;
    let phase = rng() * Math.PI * 2;
    const st = [[0, 0], [0, 0], [0, 0]];
    const tmp = new Float32Array(b - a);
    let peak = 1e-6;

    for (let idx = 0; idx < tmp.length; idx++) {
      const t = idx / SR;
      const u = t / dur;
      const glide = t < scoopSec ? scoop * (1 - t / scoopSec) : 0;
      const vib = vibDepth * Math.sin(2 * Math.PI * vibHz * t) * Math.min(1, t / 0.10);
      const midi = m + glide + vib;
      const f0 = 440 * 2 ** ((midi - 69) / 12);
      phase += 2 * Math.PI * f0 / SR;

      let glottal = 0;
      const maxH = Math.min(14, Math.floor((SR * 0.42) / f0));
      for (let h = 1; h <= maxH; h++) {
        glottal += Math.sin(h * phase) / (h ** 0.88);
      }

      let y = 0;
      for (let k = 0; k < 3; k++) {
        const f = v1[k][0] + (v2[k][0] - v1[k][0]) * u;
        const bw = v1[k][1] + (v2[k][1] - v1[k][1]) * u;
        const g = v1[k][2] + (v2[k][2] - v1[k][2]) * u;
        const [b0, a1, a2] = biquadCoeffs(f, bw);
        const s = st[k];
        const out = b0 * glottal - a1 * s[0] - a2 * s[1];
        s[1] = s[0];
        s[0] = out;
        y += g * out;
      }

      const atk = Math.min(1, t / 0.025);
      const rel = Math.min(1, (dur - t) / 0.032);
      const swell = 1 + (opts.swell ?? 0) * Math.sin(Math.PI * u);
      const val = y * atk * rel * swell;
      tmp[idx] = val;
      peak = Math.max(peak, Math.abs(val));
    }

    const scale = amp / peak;
    for (let idx = 0; idx < tmp.length; idx++) {
      buf[a + idx] += tmp[idx] * scale;
    }
  }

  function addBreath(buf, start, dur, amp, rng) {
    const a = Math.max(0, Math.round(start * SR));
    const b = Math.min(buf.length, Math.round((start + dur) * SR));
    let lp = 0;
    for (let i = a; i < b; i++) {
      const t = (i - a) / SR;
      const env = Math.sin(Math.PI * t / dur);
      const n = rng() * 2 - 1;
      lp = 0.78 * lp + 0.22 * n;
      buf[i] += amp * env * (n - lp * 0.5);
    }
  }

  function addPiano(buf, m, start, dur, amp, rng) {
    const a = Math.max(0, Math.round(start * SR));
    const b = Math.min(buf.length, Math.round((start + dur) * SR));
    const f = 440 * 2 ** ((m - 69) / 12);
    let phase = rng() * Math.PI * 2;
    for (let i = a; i < b; i++) {
      const t = (i - a) / SR;
      phase += 2 * Math.PI * f / SR;
      const env = Math.min(1, t / 0.008) * Math.exp(-t * 3.1);
      buf[i] += amp * env * (0.78 * Math.sin(phase) + 0.22 * Math.sin(2 * phase));
    }
  }

  function addTailEcho(buf, taps = [[0.042, 0.18], [0.095, 0.10], [0.165, 0.05]]) {
    const src = buf.slice();
    for (const [dSec, g] of taps) {
      const d = Math.round(dSec * SR);
      for (let i = d; i < buf.length; i++) buf[i] += src[i - d] * g;
    }
  }

  function buildCases() {
    const rng = mulberry32(20261229);
    const cases = [];

    function makeSeg(id, mode, dur, fn) {
      const pcm = new Float32Array(Math.round(dur * SR));
      const truth = [];
      const sing = (m, s, d, amp = 0.24, opts = {}) => {
        truth.push({ m, start: +s.toFixed(4), end: +(s + d).toFixed(4) });
        addVowelNote(pcm, m, s, d, amp, rng, opts);
      };
      const harm = (m, s, d, amp = 0.08, opts = {}) => addVowelNote(pcm, m, s, d, amp, rng, opts);
      const chord = (ms, s, d, amp = 0.065) => {
        for (const m of ms) addPiano(pcm, m, s, d, amp, rng);
      };
      const breath = (s, d = 0.09, amp = 0.015) => addBreath(pcm, s, d, amp, rng);
      fn({ pcm, sing, harm, chord, breath });
      for (let i = 0; i < pcm.length; i++) {
        pcm[i] = Math.max(-0.98, Math.min(0.98, pcm[i] + (rng() * 2 - 1) * 0.001));
      }
      cases.push({ id, mode, duration: dur, truth, pcm });
    }

    // 1. solo: mid-register scale with changing vowel formants
    makeSeg("solo_01_vowel_scale", "solo", 4.6, ({ sing, breath }) => {
      const seq = [
        [60, 'a'], [62, 'e'], [64, 'i'], [65, 'o'],
        [67, 'u'], [65, 'a'], [64, 'o'], [60, 'm'],
      ];
      seq.forEach(([m, v], i) => sing(m, 0.18 + i * 0.50, 0.43, 0.25, { vowel: v, vibDepth: 0.12 }));
      breath(2.12, 0.08, 0.014);
    });

    // 2. solo: unequal durations + pitch scoop + vibrato + breath pauses
    makeSeg("solo_02_scoop_vibrato", "solo", 4.8, ({ sing, breath }) => {
      sing(62, 0.18, 0.28, 0.22, { vowel: 'a', scoop: -0.9, vibDepth: 0.18 });
      sing(64, 0.48, 0.28, 0.24, { vowel: 'e', scoop: -0.7, vibDepth: 0.18 });
      sing(67, 0.78, 0.85, 0.28, { vowel: 'o', vowelEnd: 'a', scoop: -1.1, vibDepth: 0.25, swell: 0.25 });
      breath(1.68, 0.11, 0.018);
      sing(69, 2.05, 0.30, 0.23, { vowel: 'i', scoop: -0.8, vibDepth: 0.16 });
      sing(67, 2.38, 0.55, 0.25, { vowel: 'u', scoop: -0.6, vibDepth: 0.22 });
      sing(64, 3.05, 0.32, 0.21, { vowel: 'e', scoop: -0.5, vibDepth: 0.15 });
      sing(62, 3.42, 0.95, 0.20, { vowel: 'm', scoop: -0.7, vibDepth: 0.20 });
    });

    // 3. solo: low chest register + dynamic swells
    makeSeg("solo_03_low_chest", "solo", 4.4, ({ sing, breath }) => {
      const notes = [
        [55, 0.20, 0.52, 0.16, 'u'], [57, 0.76, 0.52, 0.22, 'o'],
        [59, 1.32, 0.75, 0.28, 'a'], [60, 2.35, 0.48, 0.24, 'o'],
        [57, 2.88, 0.48, 0.18, 'u'], [55, 3.40, 0.75, 0.14, 'm'],
      ];
      for (const [m, s, d, a, v] of notes) sing(m, s, d, a, { vowel: v, vibDepth: 0.16, scoop: -0.6 });
      breath(2.12, 0.10, 0.016);
    });

    // 4. solo: high register agility with unequal onsets
    makeSeg("solo_04_high_agile", "solo", 4.5, ({ sing, breath }) => {
      const notes = [
        [65, 0.20, 0.26, 0.22, 'a'], [69, 0.48, 0.26, 0.25, 'e'],
        [72, 0.76, 0.55, 0.28, 'i'], [74, 1.36, 0.32, 0.26, 'a'],
        [77, 1.72, 0.70, 0.27, 'i'], [76, 2.75, 0.32, 0.23, 'e'],
        [72, 3.12, 0.42, 0.22, 'o'], [69, 3.60, 0.65, 0.19, 'u'],
      ];
      for (const [m, s, d, a, v] of notes) sing(m, s, d, a, { vowel: v, vibDepth: 0.18, scoop: -0.5 });
      breath(2.48, 0.10, 0.016);
    });

    // 5. solo: room tail + rests + hum-to-open vowel morph
    makeSeg("solo_05_room_tail_breath", "solo", 5.0, ({ pcm, sing, breath }) => {
      sing(60, 0.20, 0.80, 0.20, { vowel: 'm', vowelEnd: 'a', vibDepth: 0.20, scoop: -0.7 });
      sing(64, 1.05, 0.65, 0.26, { vowel: 'a', vowelEnd: 'o', vibDepth: 0.22 });
      breath(1.75, 0.12, 0.018);
      sing(67, 2.20, 0.45, 0.25, { vowel: 'e', vibDepth: 0.16 });
      sing(65, 2.70, 0.45, 0.23, { vowel: 'i', vibDepth: 0.16 });
      sing(64, 3.20, 0.90, 0.21, { vowel: 'o', vowelEnd: 'm', vibDepth: 0.24 });
      addTailEcho(pcm);
    });

    // 6. mix: vowel scale over soft piano block chords + room tail
    makeSeg("mix_06_piano_chords", "mix", 4.8, ({ pcm, sing, chord }) => {
      const seq = [[60, 'a'], [62, 'e'], [64, 'i'], [65, 'o'], [67, 'u'], [64, 'a'], [62, 'o'], [60, 'm']];
      seq.forEach(([m, v], i) => sing(m, 0.22 + i * 0.50, 0.42, 0.25, { vowel: v, vibDepth: 0.15 }));
      [[48, 52, 55], [53, 57, 60], [55, 59, 62], [48, 52, 55]].forEach((c, i) => chord(c, 0.22 + i * 1.0, 0.95, 0.065));
      addTailEcho(pcm, [[0.038, 0.14], [0.085, 0.07]]);
    });

    // 7. mix: unequal vocal with scoop & vibrato over rolling piano bass
    makeSeg("mix_07_rolling_bass", "mix", 5.2, ({ sing, chord, breath }) => {
      sing(67, 0.22, 0.35, 0.24, { vowel: 'a', scoop: -0.8, vibDepth: 0.18 });
      sing(69, 0.60, 0.35, 0.25, { vowel: 'e', scoop: -0.6, vibDepth: 0.18 });
      sing(72, 0.98, 0.88, 0.28, { vowel: 'o', scoop: -1.0, vibDepth: 0.24 });
      breath(1.90, 0.10, 0.015);
      sing(71, 2.35, 0.42, 0.24, { vowel: 'i', scoop: -0.6, vibDepth: 0.18 });
      sing(69, 2.82, 0.42, 0.23, { vowel: 'u', scoop: -0.5, vibDepth: 0.18 });
      sing(67, 3.30, 1.05, 0.25, { vowel: 'a', vowelEnd: 'm', vibDepth: 0.22 });
      const bass = [48, 55, 60, 55, 43, 50, 55, 50, 45, 52, 57, 52, 43, 50, 55, 48];
      bass.forEach((m, i) => chord([m], 0.18 + i * 0.28, 0.26, 0.07));
    });

    // 8. mix: vocal melody with soft lower harmony + vowel morph
    makeSeg("mix_08_soft_harmony", "mix", 4.6, ({ sing, harm, breath }) => {
      const mel = [
        [64, 60, 0.20, 0.50, 'a'], [67, 64, 0.74, 0.50, 'e'],
        [69, 65, 1.28, 0.75, 'o'], [67, 64, 2.35, 0.45, 'i'],
        [65, 62, 2.84, 0.45, 'u'], [64, 60, 3.34, 0.85, 'a'],
      ];
      for (const [m, h, s, d, v] of mel) {
        sing(m, s, d, 0.25, { vowel: v, vibDepth: 0.16, scoop: -0.6 });
        harm(h, s + 0.01, d - 0.02, 0.085, { vowel: v, vibDepth: 0.12 });
      }
      breath(2.08, 0.10, 0.014);
    });

    // 9. mix: low-register vocal with upper piano chords + rests
    makeSeg("mix_09_low_register_piano", "mix", 5.0, ({ sing, chord, breath }) => {
      const mel = [
        [57, 0.22, 0.55, 'o'], [60, 0.82, 0.55, 'a'],
        [64, 1.42, 0.75, 'e'], [62, 2.55, 0.50, 'u'],
        [60, 3.10, 0.50, 'o'], [57, 3.65, 0.90, 'm'],
      ];
      for (const [m, s, d, v] of mel) sing(m, s, d, 0.25, { vowel: v, vibDepth: 0.18, scoop: -0.7 });
      breath(2.22, 0.10, 0.015);
      [[69, 72], [71, 74], [69, 72]].forEach((c, i) => chord(c, 0.22 + i * 1.45, 1.15, 0.055));
    });

    // 10. mix: wide dynamics + piano bass/chords + room echo tail
    makeSeg("mix_10_dynamic_tail", "mix", 5.4, ({ pcm, sing, chord, breath }) => {
      sing(60, 0.20, 0.55, 0.11, { vowel: 'm', vibDepth: 0.12 });
      sing(64, 0.80, 0.55, 0.20, { vowel: 'o', vibDepth: 0.16, scoop: -0.6 });
      sing(67, 1.40, 0.85, 0.32, { vowel: 'a', vibDepth: 0.24, scoop: -0.9, swell: 0.2 });
      breath(2.30, 0.12, 0.016);
      sing(65, 2.75, 0.45, 0.22, { vowel: 'i', vibDepth: 0.16 });
      sing(64, 3.25, 0.45, 0.16, { vowel: 'e', vibDepth: 0.14 });
      sing(60, 3.75, 1.05, 0.12, { vowel: 'u', vowelEnd: 'm', vibDepth: 0.18 });
      [[48, 55], [53, 60], [55, 62], [48, 55]].forEach((c, i) => chord(c, 0.20 + i * 1.15, 1.05, 0.055));
      addTailEcho(pcm);
    });

    return cases;
  }

  window.runVowelHoldout = async () => {
    const cases = buildCases();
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


def main():
    is_before = "before" in sys.argv
    out_path = OUT / ("ag-vowels-before.json" if is_before else "ag-vowels.json")

    with lab(1024, 720) as page:
        page.evaluate(SYNTH_VOWELS)
        raw_cases = page.evaluate("window.runVowelHoldout()")

    segments = []
    tot_truth = tot_pred = tot_matched = tot_edit = 0

    for c in raw_cases:
        truth, preds = c["truth"], c["preds"]
        edit = levenshtein([t["m"] for t in truth], [p["m"] for p in preds])
        matched = match_onsets(truth, preds, 0.050)
        n_t, n_p = len(truth), len(preds)

        tot_truth += n_t
        tot_pred += n_p
        tot_matched += matched
        tot_edit += edit

        segments.append({
            "id": c["id"],
            "mode": c["mode"],
            "truth_count": n_t,
            "pred_count": n_p,
            "onset_matched": matched,
            "edit_distance": edit,
            "error": c["error"],
        })

    overall = {
        "truth_count": tot_truth,
        "pred_count": tot_pred,
        "onset_matched": tot_matched,
        "edit_distance": tot_edit,
        "precision": round(tot_matched / tot_pred, 4) if tot_pred else 0.0,
        "recall": round(tot_matched / tot_truth, 4) if tot_truth else 0.0,
    }

    report = {"overall": overall, "segments": segments}
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8")
    print("AG_VOWELS", out_path.name, json.dumps(overall, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
