"""Restore real-time POP909 tempo changes, aligned to the published score cuts.

Read-only source: the Music X Lab/POP909 archive used by build_pop.py.
Input beat_audio.txt was derived from the recording. Its ticks may be double,
half, or in a different subdivision from the MIDI, even within one piece.
Use it for an independent timing check and only correct sustained, measured
drift. Do not drive a metronome with its centisecond quantisation noise.

Output: window.Wind.popTiming[song_id] = [rounded_display_bpm, source,
    [[quarter_notes_from_score_start, seconds_from_score_start], ...]].
The rounded display tempo must never be used to replace elapsed seconds.
"""
from collections import Counter
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import sys
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'tests/results'
ARCHIVE = RESULTS / 'pop-source.zip'
DEST = ROOT / 'assets/pop-timing.js'
REPORT = RESULTS / 'pop-timing.json'
sys.path.insert(0, str(RESULTS / 'musicdeps'))
import mido

# Number of written quarter notes per audio annotation. Derive this locally
# from elapsed time. A global ratio would fail songs that switch beat units.
STEPS = np.array([1 / 3, .5, 2 / 3, .75, 1, 4 / 3, 1.5, 2])


def rows():
    return [json.loads(line[:-1]) for line in
            (ROOT / 'assets/pop.js').read_text('utf8').splitlines() if line.startswith('[')]


class Tempo:
    """Exact piecewise integration of SMF microseconds per quarter note."""

    def __init__(self, midi):
        # Last tempo wins if several events were written on the same tick.
        events = {}
        self.events = 0
        for track in midi.tracks:
            tick = 0
            for msg in track:
                tick += msg.time
                if msg.type == 'set_tempo':
                    events[tick] = msg.tempo
                    self.events += 1
        assert 0 in events and min(events.values()) > 0
        ticks = sorted(events)
        self.beats = np.array(ticks) / midi.ticks_per_beat
        self.period = np.array([events[tick] for tick in ticks]) / 1e6
        self.seconds = np.r_[0, np.cumsum(np.diff(self.beats) * self.period[:-1])]

    def time(self, beat):
        k = np.searchsorted(self.beats, beat, side='right') - 1
        return self.seconds[k] + (beat - self.beats[k]) * self.period[k]

    def position(self, time):
        k = np.searchsorted(self.seconds, time, side='right') - 1
        return self.beats[k] + (time - self.seconds[k]) / self.period[k]


def score_bounds(midi, pulses, period, row):
    """Exactly reproduce the melody reduction's retriggers, merges and pickup.

    Taking the first note-on and last note-off is wrong if an earlier note
    overlaps a later one or is retriggered. Check against every written attack.
    """
    grid = row[10]
    origin = pulses[0, 0] / period + next(
        (i for i, p in enumerate(pulses) if p[2] > .5), 0)
    track = next(t for t in midi.tracks if t.name.strip().upper() == 'MELODY')
    active, events, tick = {}, [], 0
    for msg in track:
        tick += msg.time
        if msg.type == 'note_on' and msg.velocity:
            active[msg.note] = tick
        elif msg.type in ('note_on', 'note_off') and msg.note in active:
            start = active.pop(msg.note)
            if tick > start:
                events.append((start, tick, msg.note))
    placed = {}
    for begin, end, pitch in sorted(events):
        x = round((begin / midi.ticks_per_beat - origin) * grid)
        y = max(x + 1, round((end / midi.ticks_per_beat - origin) * grid))
        if x not in placed or placed[x][0] < pitch:
            placed[x] = (pitch, y)
    first, last = min(placed), max(placed)
    assert len(placed) == row[12]
    return origin + first / grid, origin + placed[last][1] / grid


def audio_evidence(tempo, audio, start, end):
    """Compare local elapsed time and phase against the independent audio grid.

    Ten consecutive intervals must agree in duration to 2.5%, and nine tenths
    of the observations must also agree in phase within 0.115 written beats.
    This rejects spurious half-time changes and intervals bridging a pause.
    Coverage measures the union of accepted windows, once per written beat.
    """
    audio = audio[(audio >= tempo.time(start) - 1) & (audio <= tempo.time(end) + 1)]
    n = 10
    if len(audio) <= n:
        return 0., end - start, 1., []
    chunks = np.lib.stride_tricks.sliding_window_view(tempo.position(audio), n + 1)
    delta = (chunks[:, -1] - chunks[:, 0]) / n
    steps = STEPS[np.argmin(abs(np.log(delta[:, None] / STEPS)), axis=1)]
    phase = chunks - steps[:, None] * np.arange(n + 1)
    r90 = np.quantile(abs(phase - np.median(phase, axis=1, keepdims=True)), .9, axis=1)
    err = abs(delta / steps - 1)
    good = (err < .025) & (r90 < np.minimum(.115, .23 * steps))
    left = chunks[good, 0].clip(start, end)
    right = chunks[good, -1].clip(start, end)
    gaps = (np.r_[left, end] - np.r_[start, right]).clip(min=0)
    coverage = 1 - gaps.sum() / (end - start)
    return (float(coverage), float(max(gaps)),
            float(np.median(err[good])) if np.any(good) else 1.,
            sorted(set(steps[good].round(6).tolist())))


def calibrate(beats, seconds, audio):
    """Refine only long, constant-tempo spans with corroborated linear drift.

    Preserve every tempo change and ritardando. Do not infer speed changes
    from single beat detections, unit switches or local timing fluctuations.
    """
    period = np.diff(seconds) / np.diff(beats)
    changes = []
    for j in np.flatnonzero(np.diff(beats) >= 48):
        y = audio[(audio > seconds[j] + 1) & (audio < seconds[j + 1] - 1)]
        if len(y) < 40 or y[-1] - y[0] < (seconds[j + 1] - seconds[j]) * .85:
            continue
        s = period[j]
        observed = np.median(np.diff(y)) / s
        step = STEPS[np.argmin(abs(np.log(observed / STEPS)))]
        x = np.arange(len(y)) * step
        if abs((y[-1] - y[0]) / (x[-1] * s) - 1) > .015:
            continue
        # All six successive medians must indicate the same direction.
        blocks = np.array_split(np.arange(len(x)), 6)
        xb = np.array([np.median(x[b]) for b in blocks])
        offsets = np.array([np.median(y[b] - x[b] * s) for b in blocks])
        delta, c = np.polyfit(xb, offsets, 1)
        residual = abs(y - x * (s + delta) - c)
        drift = delta * x[-1]
        if abs(drift) < max(.085, 3 * np.percentile(residual, 90)):
            continue
        if max(residual) > .12 or np.percentile(residual, 90) > .045:
            continue
        if max(abs(offsets - xb * delta - c)) > abs(drift) * .16:
            continue
        if np.any(np.diff(offsets) * np.sign(delta) <= 0):
            continue
        period[j] = s + delta
        changes.append(dict(segment=int(j), fromBpm=round(float(60 / s), 6),
                            toBpm=round(float(60 / (s + delta)), 6),
                            audioBeats=len(y), driftSeconds=round(float(drift), 6)))
    return np.r_[0, np.cumsum(np.diff(beats) * period)], changes


def compact(value):
    value = round(float(value), 9)
    return int(value) if value.is_integer() else value


def build(row, archive):
    num = row[0]
    folder = 'POP909-Dataset-master/POP909/' + num + '/'

    def data(name):
        return io.BytesIO(archive.read(folder + name))

    midi = mido.MidiFile(file=data(num + '.mid'))
    pulses = np.loadtxt(data('beat_midi.txt'))
    audio = np.loadtxt(data('beat_audio.txt'))[:, 0]
    assert np.all(np.diff(pulses[:, 0]) > 0) and np.all(np.diff(audio) > 0)
    tempo = Tempo(midi)
    start, end = score_bounds(midi, pulses, tempo.period[0], row)
    inner = tempo.beats[(tempo.beats > start + 1e-8) & (tempo.beats < end - 1e-8)]
    beats = np.r_[start, inner, end]
    seconds = tempo.time(beats)
    expected = tempo.time(tempo.position(pulses[0, 0]) + np.arange(len(pulses)))
    grid_error = float(max(abs(expected - pulses[:, 0])))
    coverage, gap, error, units = audio_evidence(tempo, audio, start, end)
    # Preserve the source MIDI where the recording does not cover enough of
    # the piece. Never fill an unsupported passage with a guessed genre tempo.
    source = 'audio' if coverage >= .90 and gap <= 20 else 'midi'
    if source == 'audio':
        elapsed, corrections = calibrate(beats, seconds, audio)
    else:
        elapsed, corrections = seconds - seconds[0], []
    assert np.all(np.diff(elapsed) > 0)
    bpm = math.floor(60 * (end - start) / elapsed[-1] + .5)
    points = [[compact(x - start), compact(y)] for x, y in zip(beats, elapsed)]
    report = dict(id='pop-' + num, name=row[1], source=source, oldBpm=row[4], bpm=bpm,
                  startBeat=compact(start), startSeconds=compact(seconds[0]),
                  beats=points[-1][0], seconds=points[-1][1], events=tempo.events,
                  segments=len(points) - 1, midiSeconds=compact(seconds[-1] - seconds[0]),
                  midiGridMaxError=round(grid_error, 8),
                  audioCoverage=round(coverage, 6), audioUnits=units,
                  longestUnverifiedBeats=round(gap, 4),
                  medianAcceptedWindowRelativeError=round(error, 7),
                  corrections=corrections)
    return [bpm, source, points], report


def main():
    entries, reports = {}, []
    with zipfile.ZipFile(ARCHIVE) as archive:
        for row in rows():
            result, report = build(row, archive)
            entries[report['id']] = result
            reports.append(report)
    assert len(entries) == len(reports) == 908
    summary = dict(archiveSha256=sha256(ARCHIVE.read_bytes()).hexdigest(),
                   songs=len(entries), tempoEvents=sum(x['events'] for x in reports),
                   sourceCounts=Counter(x['source'] for x in reports),
                   variableSongs=sum(x['segments'] > 1 for x in reports),
                   calibratedSongs=sum(bool(x['corrections']) for x in reports),
                   correctedBpm=sum(x['oldBpm'] != x['bpm'] for x in reports))
    DEST.write_text('/* Music X Lab POP909: time from the written melody start. See SOURCES.md. */\n'
                    'window.Wind.popTiming=' + json.dumps(entries, separators=(',', ':')) +
                    ';\n', encoding='utf8', newline='\n')
    REPORT.write_text(json.dumps(dict(summary=summary, details=reports),
                                 ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps(summary, indent=2), DEST.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
