"""Balance neighbouring recorded reeds while retaining their attacks and air.
This runs once at build time. No new pitch, start time or oscillator is added.
"""
import numpy as np
from scipy import signal


def measure(y, rate, f0, partials):
    # Average across the steady section, away from attack and loop transition.
    window = y[int(rate * .25):int(rate * 1.4)]
    spectrum = np.abs(np.fft.rfft(window * np.hanning(len(window)))) ** 2
    frequency = np.fft.rfftfreq(len(window), 1 / rate)
    radius = min(.31 * f0, 45)
    power = np.array([spectrum[np.abs(frequency - h * f0) < radius].sum()
                      for h in partials])
    assert power[0] > 0
    db = 10 * np.log10(power / power[0] + 1.e-12)
    # Never try to replace a missing partial at the top of the instrument.
    return np.where((partials * f0 < .46 * rate) & (db > -56), db, np.nan)


def pressure(y, rate):
    # A loud or fading raw take otherwise changes the strength of short notes
    # depending on the sample offset. Keep the original start and fine movement.
    half = int(.086 * rate)
    win = np.hanning(2 * half + 1)
    power = signal.fftconvolve(np.pad(y*y, half, mode='reflect'), win / win.sum(), mode='valid')
    level = np.sqrt(np.maximum(power, 1.e-12))
    target = np.median(level[int(.24*rate):int(1.45*rate)])
    ratio = np.clip(target / level, .60, 1.64)
    mix = .73 * np.clip((np.arange(len(y)) / rate - .018) / .074, 0, 1)
    return y * np.exp(mix * np.log(ratio))


def voice(samples, rate, name):
    """Return equalized mono takes, before the loop splice, for one instrument."""
    keys = np.array(sorted(samples))
    f0 = np.array([440 * 2**((k - 69 + samples[k][1] / 100) / 12) for k in keys])
    parts = np.arange(1, 22)
    db = np.array([measure(samples[k][0][:,0], rate, f, parts) for k,f in zip(keys, f0)])
    ok = np.isfinite(db)
    assert np.all(ok[:, 0])
    result = {}
    for i, key in enumerate(keys):
        # Gaussian average in semitones, independently for each overtone.
        # Stay close to the source at low levels to avoid boosting hiss.
        weights = np.exp(-.5 * ((keys-key) / 6.2)**2)[:, None] * ok
        mean = (weights * np.nan_to_num(db)).sum(axis=0) / np.maximum(weights.sum(axis=0), 1.e-9)
        diff = np.where(ok[i], mean-db[i], 0)
        correction = np.clip(.83 * diff, -10., 9.)
        # Gently reduce the exposed upper partials of the warmer voice.
        freq = parts * f0[i]
        correction -= (1.75 if name == 'reed' else .45) * np.clip((freq-1550)/2200, 0, 1)
        keep = freq < rate * .48
        freq, correction = freq[keep], correction[keep]
        # A symmetric FIR preserves relative phase, with no delay in 'same' mode.
        taps = signal.firwin2(513, np.r_[0, freq, rate/2],
                              10**(np.r_[0, correction, min(0,correction[-1])]/20), fs=rate)
        raw = samples[key][0][:,0]
        filtered = signal.fftconvolve(raw, taps, mode='same')
        result[int(key)] = pressure(filtered, rate)[:, None]
    return result
