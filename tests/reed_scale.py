"""Measure pitch, level and harmonic continuity across C4..D7 for reed & bright."""
from browser_lab import lab, OUT
import base64
import json
import sys
import numpy as np

RATE = 24000
DUR = 1.0
TOTAL_SAMPLES = int(RATE * DUR)
STEADY_FROM = int(RATE * 0.14)
STEADY_TO = int(RATE * 0.88)
MIDI_RANGE = range(60, 99)  # C4..D7
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_name(m):
    return f"{NAMES[m % 12]}{m // 12 - 1}"


def yin_pitch(x, fs):
    """Estimate fundamental frequency (Hz) via FFT-accelerated YIN CMNDF."""
    n = len(x)
    w = min(n // 2, 4096)
    f_min, f_max = 180.0, 3200.0
    tau_min = max(2, int(fs / f_max))
    tau_max = min(w - 2, int(fs / f_min))

    # Autocorrelation via FFT of x[0:w] and x[0:w+tau_max]
    m_fft = 1 << int(np.ceil(np.log2(n + w)))
    fx = np.fft.rfft(x[:w], n=m_fft)
    fy = np.fft.rfft(x[: w + tau_max], n=m_fft)
    acf = np.fft.irfft(np.conj(fx) * fy, n=m_fft)[: tau_max + 1]

    sq = x[: w + tau_max] ** 2
    cs = np.concatenate(([0.0], np.cumsum(sq)))
    e0 = cs[w]
    taus = np.arange(1, tau_max + 1)
    e_tau = cs[w + taus] - cs[taus]
    diff = np.maximum(0.0, e0 + e_tau - 2.0 * acf[1 : tau_max + 1])

    cmndf = np.ones(tau_max + 1, dtype=np.float64)
    cmndf[1:] = diff / np.maximum(1e-18, np.cumsum(diff) / taus)

    # First local minimum below threshold, or global minimum in search range
    sub = cmndf[tau_min : tau_max + 1]
    tau = None
    for idx in range(1, len(sub) - 1):
        if sub[idx] < 0.15 and sub[idx] <= sub[idx - 1] and sub[idx] <= sub[idx + 1]:
            tau = tau_min + idx
            break
    if tau is None:
        tau = tau_min + int(np.argmin(sub))

    if 1 <= tau < tau_max:
        y0, y1, y2 = cmndf[tau - 1], cmndf[tau], cmndf[tau + 1]
        denom = 2.0 * (y0 - 2.0 * y1 + y2)
        if abs(denom) > 1e-12:
            tau = tau + np.clip((y0 - y2) / denom, -0.5, 0.5)
    return float(fs / tau)


def analyze_note(sig, midi):
    assert sig.shape == (TOTAL_SAMPLES,), f"Unexpected length {sig.shape} for MIDI {midi}"
    assert np.all(np.isfinite(sig)), f"Non-finite audio samples at MIDI {midi}"

    peak = float(np.max(np.abs(sig)))
    assert peak > 1e-4, f"Silent peak ({peak}) at MIDI {midi} ({note_name(midi)})"

    steady = sig[STEADY_FROM:STEADY_TO].astype(np.float64)
    steady = steady - np.mean(steady)
    rms = float(np.sqrt(np.mean(steady ** 2)))
    assert rms > 1e-4, f"Silent steady RMS ({rms}) at MIDI {midi} ({note_name(midi)})"

    rms_db = float(20.0 * np.log10(rms))
    peak_db = float(20.0 * np.log10(peak))

    # Coarse f0 via YIN, then refine via zero-padded Hann-windowed FFT log-parabolic peak
    f_yin = yin_pitch(steady, RATE)
    n_fft = 131072
    win = np.hanning(len(steady))
    spec = np.abs(np.fft.rfft(steady * win, n=n_fft))
    freqs = np.fft.rfftfreq(n_fft, 1.0 / RATE)

    lo = max(1, int(np.floor(f_yin * 0.92 * n_fft / RATE)))
    hi = min(len(spec) - 2, int(np.ceil(f_yin * 1.08 * n_fft / RATE)))
    k0 = lo + int(np.argmax(spec[lo : hi + 1]))
    y0, y1, y2 = np.log(np.maximum(1e-15, spec[k0 - 1 : k0 + 2]))
    denom = y0 - 2.0 * y1 + y2
    delta = 0.5 * (y0 - y2) / denom if abs(denom) > 1e-12 else 0.0
    f0 = float((k0 + np.clip(delta, -0.5, 0.5)) * RATE / n_fft)

    f_theo = 440.0 * (2.0 ** ((midi - 69) / 12.0))
    cents_err = float(1200.0 * np.log2(f0 / f_theo))
    assert abs(cents_err) < 35.0, (
        f"Large pitch error at MIDI {midi} ({note_name(midi)}): "
        f"measured {f0:.2f} Hz vs theo {f_theo:.2f} Hz ({cents_err:+.2f} cents)"
    )

    # Measure harmonic amplitudes H1..H8 below Nyquist
    harm_amps = []
    for h in range(1, 9):
        fh = h * f0
        if fh >= RATE * 0.48:
            break
        center = fh * n_fft / RATE
        b0 = max(1, int(np.floor(center - 3)))
        b1 = min(len(spec) - 1, int(np.ceil(center + 3)))
        harm_amps.append(float(np.max(spec[b0 : b1 + 1])))

    h_arr = np.asarray(harm_amps, dtype=np.float64)
    h_sum = float(np.sum(h_arr))
    assert h_sum > 0, f"Zero harmonic energy at MIDI {midi}"
    ks = np.arange(1, len(h_arr) + 1, dtype=np.float64)
    harmonic_centroid = float(np.sum(ks * h_arr) / h_sum)
    h2_h1_db = float(20.0 * np.log10(max(1e-9, h_arr[1]) / max(1e-9, h_arr[0]))) if len(h_arr) >= 2 else None
    h3_h1_db = float(20.0 * np.log10(max(1e-9, h_arr[2]) / max(1e-9, h_arr[0]))) if len(h_arr) >= 3 else None

    return {
        "midi": midi,
        "note": note_name(midi),
        "f0": round(f0, 3),
        "f_theo": round(f_theo, 3),
        "cents_err": round(cents_err, 2),
        "rms_dbfs": round(rms_db, 2),
        "peak_dbfs": round(peak_db, 2),
        "harmonic_centroid": round(harmonic_centroid, 3),
        "h2_h1_db": round(h2_h1_db, 2) if h2_h1_db is not None else None,
        "h3_h1_db": round(h3_h1_db, 2) if h3_h1_db is not None else None,
    }


def max_adjacent_jump(rows, key):
    best = None
    for a, b in zip(rows, rows[1:]):
        if a[key] is None or b[key] is None:
            continue
        diff = abs(b[key] - a[key])
        if best is None or diff > best["delta"]:
            best = {
                "delta": round(diff, 3),
                "from": f"{a['midi']}({a['note']})",
                "to": f"{b['midi']}({b['note']})",
                "values": [a[key], b[key]],
            }
    return best


def main():
    before = "before" in sys.argv
    out_path = OUT / ("reed-scale-before.json" if before else "reed-scale.json")

    with lab() as page:
        raw_banks = page.evaluate(
            """async ([rate, dur, total, mStart, mEnd]) => {
              const W = Wind;
              const count = mEnd - mStart + 1;
              const out = {};
              for (const bank of ['reed', 'bright']) {
                const packed = new Float32Array(count * total);
                for (let i = 0; i < count; i++) {
                  const m = mStart + i;
                  const ctx = new OfflineAudioContext(1, total, rate);
                  W.instruments.prepare(ctx);
                  W.instruments.reed(ctx.destination, m, 0, dur, false, {}, null, bank);
                  const buf = await ctx.startRendering();
                  packed.set(buf.getChannelData(0).subarray(0, total), i * total);
                }
                const bytes = new Uint8Array(packed.buffer);
                let bin = '';
                for (let p = 0; p < bytes.length; p += 0x8000) {
                  bin += String.fromCharCode(...bytes.subarray(p, p + 0x8000));
                }
                out[bank] = btoa(bin);
              }
              return out;
            }""",
            [RATE, DUR, TOTAL_SAMPLES, MIDI_RANGE.start, MIDI_RANGE.stop - 1],
        )

    results = {"rate": RATE, "duration": DUR, "steady_window": [STEADY_FROM / RATE, STEADY_TO / RATE], "banks": {}}
    for bank in ("reed", "bright"):
        pcm = np.frombuffer(base64.b64decode(raw_banks[bank]), dtype=np.float32)
        notes = []
        for idx, midi in enumerate(MIDI_RANGE):
            seg = pcm[idx * TOTAL_SAMPLES : (idx + 1) * TOTAL_SAMPLES]
            notes.append(analyze_note(seg, midi))

        jumps = {
            "rms_dbfs": max_adjacent_jump(notes, "rms_dbfs"),
            "peak_dbfs": max_adjacent_jump(notes, "peak_dbfs"),
            "cents_err": max_adjacent_jump(notes, "cents_err"),
            "harmonic_centroid": max_adjacent_jump(notes, "harmonic_centroid"),
            "h2_h1_db": max_adjacent_jump(notes, "h2_h1_db"),
        }
        results["banks"][bank] = {"notes": notes, "max_jumps": jumps}
        if not before:
            assert max(abs(n["cents_err"]) for n in notes) < 3, bank
            for metric, limit in (("rms_dbfs", 1), ("harmonic_centroid", 0.55), ("h2_h1_db", 7)):
                assert jumps[metric]["delta"] < limit, (bank, metric, jumps[metric])

        print(
            f"[{bank}] notes={len(notes)} "
            f"max|ΔRMS|={jumps['rms_dbfs']['delta']}dB ({jumps['rms_dbfs']['from']}->{jumps['rms_dbfs']['to']}) "
            f"max|ΔPeak|={jumps['peak_dbfs']['delta']}dB ({jumps['peak_dbfs']['from']}->{jumps['peak_dbfs']['to']}) "
            f"max|ΔCents|={jumps['cents_err']['delta']}c ({jumps['cents_err']['from']}->{jumps['cents_err']['to']}) "
            f"max|ΔCentroid|={jumps['harmonic_centroid']['delta']} ({jumps['harmonic_centroid']['from']}->{jumps['harmonic_centroid']['to']}) "
            f"max|ΔH2/H1|={jumps['h2_h1_db']['delta']}dB ({jumps['h2_h1_db']['from']}->{jumps['h2_h1_db']['to']})",
            flush=True,
        )

    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out_path}", flush=True)


if __name__ == "__main__":
    main()
