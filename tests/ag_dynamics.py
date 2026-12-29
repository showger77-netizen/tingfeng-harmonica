"""Isolated offline test for Wind.audioDynamics.measure(pcm, notes, mode)."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser_lab import lab

SYNTH_DYNAMICS = r"""
(() => {
  const SR = 22050;
  function addTone(buf, m, start, dur, amp) {
    const a = Math.max(0, Math.round(start * SR));
    const b = Math.min(buf.length, Math.round((start + dur) * SR));
    const f = 440 * 2 ** ((m - 69) / 12);
    for (let i = a; i < b; i++) {
      const t = (i - a) / SR;
      const env = Math.min(1, t / 0.015, (dur - t) / 0.02);
      buf[i] += amp * env * (0.74 * Math.sin(2 * Math.PI * f * t) + 0.25 * Math.sin(4 * Math.PI * f * t));
    }
  }
  function addDrum(buf, start, amp = 0.75) {
    const a = Math.max(0, Math.round(start * SR));
    const b = Math.min(buf.length, a + Math.round(0.06 * SR));
    for (let i = a; i < b; i++) {
      const t = (i - a) / SR;
      const f = 140 * Math.exp(-t * 28) + 45;
      buf[i] += amp * Math.exp(-t * 35) * Math.sin(2 * Math.PI * f * t);
    }
  }

  window.runDynamicsCases = () => {
    const measure = Wind.audioDynamics.measure;
    const out = {};

    // 1. Solo same-note dynamics (soft, loud, soft, loud)
    {
      const amps = [0.09, 0.34, 0.11, 0.36];
      const pcm = new Float32Array(Math.round(2.4 * SR));
      const notes = amps.map((a, i) => {
        const s = 0.1 + i * 0.55;
        addTone(pcm, 72, s, 0.45, a);
        return { m: 72, start: s, end: s + 0.45, confidence: 0.95 };
      });
      const v = measure(pcm, notes, 'solo');
      out.soloDynamics = { v, valid: Array.isArray(v) && v[1] > v[0] && v[3] > v[2] };
    }

    // 2. Mix mode with loud drum transients on soft notes + rolling low bass
    {
      const amps = [0.10, 0.32, 0.10, 0.34];
      const pcm = new Float32Array(Math.round(2.4 * SR));
      const notes = amps.map((a, i) => {
        const s = 0.1 + i * 0.55;
        addTone(pcm, 72, s, 0.45, a);
        return { m: 72, start: s, end: s + 0.45, confidence: 0.9 };
      });
      addDrum(pcm, 0.25, 0.85);
      addDrum(pcm, 1.35, 0.85);
      [36, 43, 48, 43, 36, 43, 48, 43].forEach((m, i) => addTone(pcm, m, 0.05 + i * 0.28, 0.24, 0.14));
      const v = measure(pcm, notes, 'mix');
      out.mixDrumBass = { v, valid: Array.isArray(v) && v[1] > v[0] && v[3] > v[2] };
    }

    // 3. Light accompaniment + gain variation (crescendo -> decrescendo)
    {
      const amps = [0.08, 0.18, 0.34, 0.16];
      const seq = [67, 69, 72, 69];
      const pcm = new Float32Array(Math.round(2.4 * SR));
      const notes = seq.map((m, i) => {
        const s = 0.1 + i * 0.55;
        addTone(pcm, m, s, 0.45, amps[i]);
        return { m, start: s, end: s + 0.45, confidence: 0.92 };
      });
      [48, 52, 55].forEach(m => addTone(pcm, m, 0.05, 2.2, 0.05));
      const v = measure(pcm, notes, 'mix');
      out.mixSwell = {
        v,
        valid: Array.isArray(v) && v.every(x => Number.isInteger(x) && x >= 1 && x <= 127) && v[2] > v[0] && v[2] > v[3],
      };
    }

    // 4. Silence / tiny noise floor -> undefined
    {
      const pcm = new Float32Array(Math.round(1.5 * SR));
      for (let i = 0; i < pcm.length; i++) pcm[i] = 0.0003 * Math.sin(i * 0.17);
      const notes = [
        { m: 72, start: 0.1, end: 0.5, confidence: 0.4 },
        { m: 74, start: 0.6, end: 1.0, confidence: 0.4 },
      ];
      const v = measure(pcm, notes, 'solo');
      out.silence = { v: v === undefined ? null : v, valid: v === undefined };
    }

    // 5. Long held notes (8s each) stay fast and preserve contrast
    {
      const pcm = new Float32Array(Math.round(16.5 * SR));
      addTone(pcm, 67, 0.1, 8.0, 0.10);
      addTone(pcm, 67, 8.3, 8.0, 0.35);
      const notes = [
        { m: 67, start: 0.1, end: 8.1, confidence: 0.95 },
        { m: 67, start: 8.3, end: 16.3, confidence: 0.95 },
      ];
      const t0 = performance.now();
      const v = measure(pcm, notes, 'solo');
      const ms = +(performance.now() - t0).toFixed(2);
      out.longNotes = { v, ms, valid: Array.isArray(v) && v[1] > v[0] && ms < 200 };
    }

    return out;
  };
})();
"""


def main():
    with lab(1024, 720) as page:
        has_api = page.evaluate("() => typeof window.Wind?.audioDynamics?.measure === 'function'")
        assert has_api, "Wind.audioDynamics.measure is not loaded in this build"
        page.evaluate(SYNTH_DYNAMICS)
        res = page.evaluate("window.runDynamicsCases()")
        print("AG_DYNAMICS", json.dumps(res, ensure_ascii=False), flush=True)
        for name, item in res.items():
            assert item["valid"], (name, item)
        print("PASS ag_dynamics", flush=True)


if __name__ == "__main__":
    main()
