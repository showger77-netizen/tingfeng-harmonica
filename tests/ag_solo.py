"""Isolated offline test for audio.js solo mode using synthetic test PCM (scale/test tones only)."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser_lab import lab

SYNTH_HELPERS = r"""
(() => {
  const SR = 22050;
  window.synthCases = {
    semitones() {
      const seq = [72, 73, 74, 73, 72], dur = 0.25;
      const out = new Float32Array(Math.round(seq.length * dur * SR));
      seq.forEach((m, k) => {
        const f = 440 * 2 ** ((m - 69) / 12);
        const a = Math.round(k * dur * SR), b = Math.round((k + 1) * dur * SR);
        for (let i = a; i < b; i++) {
          const t = (i - a) / SR;
          const env = Math.min(1, t / 0.015, (dur - t) / 0.015);
          out[i] = 0.28 * env * (Math.sin(2 * Math.PI * f * t) + 0.3 * Math.sin(4 * Math.PI * f * t));
        }
      });
      return out;
    },
    tonguing(dur=0.18) {
      // 4 consecutive C5 (72) notes, 0.18s each, with ~38% dip (0.62 trough) between strokes
      const count = 4, total = count * dur;
      const out = new Float32Array(Math.round(total * SR));
      const f = 440 * 2 ** ((72 - 69) / 12);
      for (let i = 0; i < out.length; i++) {
        const t = i / SR;
        const local = t % dur;
        let env = 1;
        if (local < 0.016 && t > 0.05) env = 0.60 + 0.40 * (local / 0.016);
        else if (dur - local < 0.016 && t < total - 0.05) env = 0.60 + 0.40 * ((dur - local) / 0.016);
        out[i] = 0.28 * env * (Math.sin(2 * Math.PI * f * t) + 0.25 * Math.sin(4 * Math.PI * f * t));
      }
      return out;
    },
    fastTonguing(){return this.tonguing(.125);},
    vibrato() {
      // Slightly sharp C5 (+0.30 semitone) with +/-0.25 semitone vibrato at 5.5 Hz for 0.8s
      const dur = 0.8, out = new Float32Array(Math.round(dur * SR));
      let phase = 0;
      for (let i = 0; i < out.length; i++) {
        const t = i / SR;
        const midi = 72.30 + 0.25 * Math.sin(2 * Math.PI * 5.5 * t);
        const f = 440 * 2 ** ((midi - 69) / 12);
        phase += 2 * Math.PI * f / SR;
        const env = Math.min(1, t / 0.02, (dur - t) / 0.02);
        out[i] = 0.26 * env * (Math.sin(phase) + 0.25 * Math.sin(2 * phase));
      }
      return out;
    },
    fastSemitones() {
      // Fast real semitones (0.13s each) must NOT be merged
      const seq = [72, 73, 72, 73], dur = 0.13;
      const out = new Float32Array(Math.round(seq.length * dur * SR));
      seq.forEach((m, k) => {
        const f = 440 * 2 ** ((m - 69) / 12);
        const a = Math.round(k * dur * SR), b = Math.round((k + 1) * dur * SR);
        for (let i = a; i < b; i++) {
          const t = (i - a) / SR;
          const env = Math.min(1, t / 0.01, (dur - t) / 0.01);
          out[i] = 0.28 * env * (Math.sin(2 * Math.PI * f * t) + 0.3 * Math.sin(4 * Math.PI * f * t));
        }
      });
      return out;
    },
    slowVibrato() {
      // Negative control: sustained note with slow gentle amplitude vibrato (~24% dip at 3.5 Hz) must NOT split
      const dur = 0.9, out = new Float32Array(Math.round(dur * SR));
      const f = 440 * 2 ** ((72 - 69) / 12);
      for (let i = 0; i < out.length; i++) {
        const t = i / SR;
        const am = 0.88 - 0.12 * Math.sin(2 * Math.PI * 3.5 * t);
        const env = Math.min(1, t / 0.02, (dur - t) / 0.02);
        out[i] = 0.28 * env * am * (Math.sin(2 * Math.PI * f * t) + 0.25 * Math.sin(4 * Math.PI * f * t));
      }
      return out;
    },
    quietAfterTransient() {
      // 25ms loud transient (amp 1.0) + 60ms gap + 0.45s quiet G4 (67, amp 0.012 -> rms ~0.0085 < 0.011)
      const dur = 0.55, out = new Float32Array(Math.round(dur * SR));
      for (let i = 0; i < Math.round(0.025 * SR); i++) {
        out[i] = 0.98 * Math.sin(2 * Math.PI * 520 * (i / SR));
      }
      const f = 440 * 2 ** ((67 - 69) / 12);
      const start = Math.round(0.085 * SR), end = Math.round(0.535 * SR);
      for (let i = start; i < end; i++) {
        const t = (i - start) / SR;
        const env = Math.min(1, t / 0.02, (0.45 - t) / 0.02);
        out[i] = 0.012 * env * (Math.sin(2 * Math.PI * f * t) + 0.2 * Math.sin(4 * Math.PI * f * t));
      }
      return out;
    }
  };
})();
"""


with lab(1024, 720) as page:
    page.evaluate(SYNTH_HELPERS)
    results = page.evaluate(
        r"""async () => {
          const out = {};
          for (const name of ['semitones', 'fastSemitones', 'tonguing', 'fastTonguing', 'vibrato', 'slowVibrato', 'quietAfterTransient']) {
            const pcm = window.synthCases[name]();
            let notes;
            try{notes=await Wind.audio.extract(pcm, { mode: 'solo' });}
            catch(e){out[name]={count:0,midis:[],error:String(e)};continue;}
            out[name] = {
              count: notes.length,
              midis: notes.map(n => n.m),
              starts: notes.map(n => +n.start.toFixed(3)),
              durations: notes.map(n => +(n.end - n.start).toFixed(3)),
            };
          }
          return out;
        }"""
    )
    print("AG_SOLO_METRICS", json.dumps(results, ensure_ascii=False), flush=True)

    semi = results["semitones"]
    assert semi["midis"] == [72, 73, 74, 73, 72], semi
    assert all(abs(s - i * 0.25) < 0.04 for i, s in enumerate(semi["starts"])), semi

    fast_semi = results["fastSemitones"]
    assert fast_semi["midis"] == [72, 73, 72, 73], fast_semi

    tong = results["tonguing"]
    assert tong["count"] == 4 and tong["midis"] == [72, 72, 72, 72], tong
    fast=results["fastTonguing"]
    assert fast["midis"] == [72]*4 and all(abs(s-.125*i)<.025 for i,s in enumerate(fast['starts'])),fast

    vib = results["vibrato"]
    assert vib["count"] == 1 and vib["midis"] == [72], vib
    assert vib["durations"][0] >= 0.70, vib

    slow_vib = results["slowVibrato"]
    assert slow_vib["count"] == 1 and slow_vib["midis"] == [72], slow_vib

    quiet = results["quietAfterTransient"]
    assert 67 in quiet["midis"], quiet

    print("PASS ag_solo")
