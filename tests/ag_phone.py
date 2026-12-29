"""Phone recording stress benchmark: real Wind.audio.decode(WAV) -> Wind.audio.extract."""
from pathlib import Path
import base64
import io
import json
import math
import random
import struct
import sys
import wave

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ag_holdout import levenshtein, match_onsets
from browser_lab import lab, OUT

SR = 22050


def add_reed(buf, m, start, dur, amp, rng, vib_depth=0.0, vib_hz=5.5, dip=False):
    a = max(0, round(start * SR))
    b = min(len(buf), round((start + dur) * SR))
    phase = rng.random() * math.tau
    for i in range(a, b):
        t = (i - a) / SR
        midi = m + vib_depth * math.sin(math.tau * vib_hz * t)
        f = 440.0 * (2.0 ** ((midi - 69) / 12.0))
        phase += math.tau * f / SR
        atk = (0.56 + 0.44 * (t / 0.02)) if (dip and t < 0.02) else min(1.0, t / 0.016)
        rel = min(1.0, (dur - t) / 0.02)
        wave_v = 0.72 * math.sin(phase) + 0.24 * math.sin(2.0 * phase) + 0.10 * math.sin(3.0 * phase)
        buf[i] += amp * atk * rel * wave_v


def add_piano(buf, m, start, dur, amp, rng):
    a = max(0, round(start * SR))
    b = min(len(buf), round((start + dur) * SR))
    f = 440.0 * (2.0 ** ((m - 69) / 12.0))
    phase = rng.random() * math.tau
    for i in range(a, b):
        t = (i - a) / SR
        phase += math.tau * f / SR
        env = min(1.0, t / 0.008) * math.exp(-t * 3.0)
        buf[i] += amp * env * (0.8 * math.sin(phase) + 0.22 * math.sin(2.0 * phase))


def encode_wav(left, right=None):
    buf = io.BytesIO()
    ch = 1 if right is None else 2
    with wave.open(buf, "wb") as w:
        w.setnchannels(ch)
        w.setframerate(SR)
        w.setsampwidth(2)
        if right is None:
            pcm = [max(-32767, min(32767, round(x * 32767.0))) for x in left]
        else:
            pcm = []
            for l, r in zip(left, right):
                pcm.append(max(-32767, min(32767, round(l * 32767.0))))
                pcm.append(max(-32767, min(32767, round(r * 32767.0))))
        w.writeframes(struct.pack("<" + "h" * len(pcm), *pcm))
    return buf.getvalue()


def build_cases():
    rng = random.Random(20261228)
    cases = []

    def add_case(cid, mode, dur, fn):
        n = round(dur * SR)
        left = [0.0] * n
        truth = []

        def lead(m, s, d, amp=0.25, **kw):
            truth.append({"m": m, "start": round(s, 4), "end": round(s + d, 4)})
            add_reed(left, m, s, d, amp, rng, **kw)

        def chord(ms, s, d, amp=0.06):
            for m in ms:
                add_piano(left, m, s, d, amp, rng)

        right = fn(left, lead, chord)
        cases.append({
            "id": cid,
            "mode": mode,
            "duration": dur,
            "truth": truth,
            "wav_b64": base64.b64encode(encode_wav(left, right)).decode("ascii"),
        })

    # 1. solo normal reference
    def c1(left, lead, _):
        for i, m in enumerate([60, 62, 64, 65, 67, 65, 64, 62]):
            lead(m, 0.15 + i * 0.40, 0.34, 0.25)
    add_case("solo_01_normal_ref", "solo", 3.6, c1)

    # 2. mix normal reference
    def c2(left, lead, chord):
        for i, m in enumerate([67, 69, 71, 72, 74, 72, 71, 67]):
            lead(m, 0.20 + i * 0.45, 0.38, 0.25)
        for i, c in enumerate([[48, 52, 55], [55, 59, 62], [48, 52, 55]]):
            chord(c, 0.20 + i * 1.2, 1.1, 0.06)
    add_case("mix_02_normal_ref", "mix", 4.0, c2)

    # 3. solo ultra-quiet (~0.002 peak) with good SNR
    def c3(left, lead, _):
        for i, m in enumerate([64, 67, 69, 72, 69, 67, 64]):
            lead(m, 0.20 + i * 0.48, 0.40, 0.0022)
        for i in range(len(left)):
            left[i] += (rng.random() * 2 - 1) * 1.5e-5
    add_case("solo_03_tiny_clean", "solo", 3.8, c3)

    # 4. stereo WAV with one channel completely silent
    def c4(left, lead, _):
        for i, m in enumerate([60, 64, 67, 72, 67, 64, 60]):
            lead(m, 0.20 + i * 0.48, 0.40, 0.24)
        return [0.0] * len(left)
    add_case("solo_04_one_channel_silent", "solo", 3.8, c4)

    # 5. stereo WAV with inverted (antiphase) channels
    def c5(left, lead, _):
        for i, m in enumerate([62, 65, 69, 74, 69, 65, 62]):
            lead(m, 0.20 + i * 0.48, 0.40, 0.24)
        return [-x for x in left]
    add_case("solo_05_inverted_stereo", "solo", 3.8, c5)

    # 6. solo with 50Hz mains hum
    def c6(left, lead, _):
        for i, m in enumerate([67, 69, 72, 74, 72, 69, 67]):
            lead(m, 0.20 + i * 0.50, 0.42, 0.22)
        for i in range(len(left)):
            t = i / SR
            left[i] += 0.08 * math.sin(math.tau * 50.0 * t) + 0.025 * math.sin(math.tau * 100.0 * t)
    add_case("solo_06_hum_50hz", "solo", 4.0, c6)

    # 7. mix with light accompaniment + 60Hz mains hum
    def c7(left, lead, chord):
        for i, m in enumerate([60, 62, 64, 67, 69, 67, 64]):
            lead(m, 0.25 + i * 0.50, 0.42, 0.23)
        for i, c in enumerate([[48, 55], [53, 60], [48, 55]]):
            chord(c, 0.25 + i * 1.25, 1.15, 0.055)
        for i in range(len(left)):
            t = i / SR
            left[i] += 0.07 * math.sin(math.tau * 60.0 * t)
    add_case("mix_07_hum_60hz_acomp", "mix", 4.1, c7)

    # 8. short loud transient followed by vibrato melody + rests
    def c8(left, lead, _):
        for i in range(round(0.025 * SR)):
            left[round(0.08 * SR) + i] += 0.90 * math.sin(math.tau * 540.0 * (i / SR))
        lead(72, 0.30, 0.85, 0.14, vib_depth=0.22, vib_hz=5.4)
        # rest 1.15..1.65
        lead(74, 1.65, 0.85, 0.18, vib_depth=0.20, vib_hz=5.6)
        # rest 2.50..2.95
        lead(76, 2.95, 0.95, 0.20, vib_depth=0.22, vib_hz=5.5)
    add_case("solo_08_transient_vibrato", "solo", 4.2, c8)

    # 9. mix with rests + dynamic changes
    def c9(left, lead, chord):
        lead(67, 0.20, 0.45, 0.10)
        lead(69, 0.70, 0.45, 0.14)
        # rest 1.15..1.75
        lead(72, 1.75, 0.50, 0.28)
        lead(74, 2.30, 0.50, 0.30)
        # rest 2.80..3.35
        lead(72, 3.35, 0.45, 0.12)
        lead(67, 3.85, 0.55, 0.10)
        for i, c in enumerate([[48, 52, 55], [53, 57, 60], [48, 52, 55]]):
            chord(c, 0.20 + i * 1.4, 1.1, 0.05)
    add_case("mix_09_rests_dynamics", "mix", 4.6, c9)

    # 10. solo same-note tonguing + rests + scale
    def c10(left, lead, _):
        lead(72, 0.20, 0.22, 0.25)
        lead(72, 0.43, 0.22, 0.25, dip=True)
        lead(72, 0.66, 0.28, 0.25, dip=True)
        # rest 0.94..1.50
        for i, m in enumerate([74, 76, 77, 79, 76]):
            lead(m, 1.50 + i * 0.44, 0.36, 0.24)
    add_case("solo_10_tonguing_rests", "solo", 4.0, c10)

    # 11. negative: pure digital silence
    add_case("neg_11_silence", "solo", 3.2, lambda *_: None)

    # 12. negative: low-level room noise + faint 50Hz hum
    def c12(left, *_):
        for i in range(len(left)):
            t = i / SR
            left[i] = 0.0005 * math.sin(math.tau * 50.0 * t) + (rng.random() * 2 - 1) * 0.0004
    add_case("neg_12_room_noise", "solo", 3.5, c12)

    return cases


def main():
    is_before = "before" in sys.argv
    out_path = OUT / ("ag-phone-before.json" if is_before else "ag-phone.json")
    cases = build_cases()

    with lab(1024, 720) as page:
        raw_results = page.evaluate(
            r"""async cases => {
              const out = [];
              for (const c of cases) {
                const bin = atob(c.wav_b64);
                const bytes = new Uint8Array(bin.length);
                for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
                const file = new File([bytes], c.id + '.wav', { type: 'audio/wav' });
                let notes = [], error = null;
                try {
                  const pcm = await Wind.audio.decode(file);
                  notes = await Wind.audio.extract(pcm, { mode: c.mode });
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
            }""",
            cases,
        )

    segments = []
    tot_truth = tot_pred = tot_matched = tot_edit = 0

    for c in raw_results:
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
    print("AG_PHONE", out_path.name, json.dumps(overall, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
