"""Independent cross-check of POP909 MELODY MIDI vs. webpage sequence & clock.

Investigates staccato/cut-off notes, quantization gaps, repeated-note issues,
and multi-tempo onset alignment (starting with pop-330 《小幸运》).
Run with `catalog` arg to batch-analyze all retained pop-### songs.
"""
import io
import json
import sys
import zipfile
from pathlib import Path
from statistics import median

import numpy as np

from browser_lab import OUT, ROOT, lab

sys.path.insert(0, str(OUT / 'musicdeps'))
import mido

ARCHIVE = OUT / 'pop-source.zip'
POP_JS = ROOT / 'assets/pop.js'
REPORT = OUT / 'vocal-reference.json'


class Tempo:
    """Exact piecewise integration of SMF microseconds per quarter note."""

    def __init__(self, midi):
        events = {0: 500000}
        self.events = 0
        for track in midi.tracks:
            tick = 0
            for msg in track:
                tick += msg.time
                if msg.type == 'set_tempo':
                    events[tick] = msg.tempo
                    self.events += 1
        ticks = sorted(events)
        self.beats = np.array(ticks, dtype=float) / midi.ticks_per_beat
        self.period = np.array([events[t] for t in ticks], dtype=float) / 1e6
        self.seconds = np.r_[0.0, np.cumsum(np.diff(self.beats) * self.period[:-1])]

    def time(self, beat):
        k = int(np.searchsorted(self.beats, beat, side='right')) - 1
        k = max(0, min(k, len(self.beats) - 1))
        return float(self.seconds[k] + (beat - self.beats[k]) * self.period[k])


def load_pop_meta():
    meta = {}
    for line in POP_JS.read_text('utf8').splitlines():
        if line.startswith('['):
            row = json.loads(line[:-1])
            meta['pop-' + row[0]] = {
                'num': row[0],
                'name': row[1],
                'artist': row[2],
                'bpm': row[4],
                'meter': row[5],
                'shift': row[8],
                'pickup': row[9],
                'grid': row[10],
            }
    return meta


def extract_midi_melody(archive, num):
    raw_bytes = archive.read(f'POP909-Dataset-master/POP909/{num}/{num}.mid')
    midi = mido.MidiFile(file=io.BytesIO(raw_bytes))
    lead = next((t for t in midi.tracks if t.name.strip().upper() == 'MELODY'), None)
    if lead is None:
        raise ValueError(f'Missing MELODY track in {num}.mid')
    tempo = Tempo(midi)
    tick = 0
    started = {}
    notes = []
    for msg in lead:
        tick += msg.time
        if msg.type == 'note_on' and msg.velocity:
            started[msg.note] = tick
        elif msg.type in ('note_off', 'note_on') and msg.note in started:
            begin = started.pop(msg.note)
            if tick > begin:
                b0 = begin / midi.ticks_per_beat
                b1 = tick / midi.ticks_per_beat
                t0 = tempo.time(b0)
                t1 = tempo.time(b1)
                notes.append({
                    'pitch': msg.note,
                    'b0': b0,
                    'b1': b1,
                    't0': t0,
                    't1': t1,
                    'dur': t1 - t0,
                })
    notes.sort(key=lambda x: (x['b0'], x['pitch']))
    bpms = [round(60.0 / p, 2) for p in tempo.period if p > 0]
    return notes, {
        'tempoEvents': tempo.events,
        'minBpm': min(bpms) if bpms else None,
        'maxBpm': max(bpms) if bpms else None,
    }


def align_sequences(web_seq, raw_notes, shift):
    """Monotonic sequence alignment by pitch with onset-time tie-breaking."""
    n, m = len(web_seq), len(raw_notes)
    if not n or not m:
        return [], list(range(n)), list(range(m))

    w0 = web_seq[0]['time']
    r0 = raw_notes[0]['t0']
    banded = n * m > 400_000
    band = max(48, abs(n - m) + 32)

    if not banded:
        dp = np.full((n + 1, m + 1), -1e18, dtype=float)
        bt = np.zeros((n + 1, m + 1), dtype=np.int8)
        dp[0, 0] = 0.0
        for i in range(1, n + 1):
            dp[i, 0] = -float(i)
            bt[i, 0] = 1
        for j in range(1, m + 1):
            dp[0, j] = -float(j)
            bt[0, j] = 2
        for i in range(1, n + 1):
            wi = web_seq[i - 1]
            wm = wi['m']
            wt = wi['time'] - w0
            for j in range(1, m + 1):
                rj = raw_notes[j - 1]
                best = dp[i - 1, j] - 1.0
                move = 1
                up_left = dp[i, j - 1] - 1.0
                if up_left > best:
                    best = up_left
                    move = 2
                if wm == rj['pitch'] + shift:
                    rt = rj['t0'] - r0
                    diag = dp[i - 1, j - 1] + 10.0 - 0.001 * abs(wt - rt)
                    if diag > best:
                        best = diag
                        move = 0
                dp[i, j] = best
                bt[i, j] = move
        pairs = []
        i, j = n, m
        while i > 0 or j > 0:
            move = bt[i, j]
            if move == 0:
                pairs.append((i - 1, j - 1))
                i -= 1
                j -= 1
            elif move == 1:
                i -= 1
            else:
                j -= 1
        pairs.reverse()
    else:
        dp = {}
        bt = {}
        dp[(0, 0)] = 0.0
        for i in range(n + 1):
            center = int(round(i * m / max(1, n)))
            j_lo = max(0, center - band)
            j_hi = min(m, center + band)
            for j in range(j_lo, j_hi + 1):
                if i == 0 and j == 0:
                    continue
                best = -1e18
                move = -1
                if i > 0 and (i - 1, j) in dp:
                    v = dp[(i - 1, j)] - 1.0
                    if v > best:
                        best, move = v, 1
                if j > 0 and (i, j - 1) in dp:
                    v = dp[(i, j - 1)] - 1.0
                    if v > best:
                        best, move = v, 2
                if i > 0 and j > 0 and (i - 1, j - 1) in dp:
                    wi = web_seq[i - 1]
                    rj = raw_notes[j - 1]
                    if wi['m'] == rj['pitch'] + shift:
                        v = dp[(i - 1, j - 1)] + 10.0 - 0.001 * abs((wi['time'] - w0) - (rj['t0'] - r0))
                        if v > best:
                            best, move = v, 0
                dp[(i, j)] = best
                bt[(i, j)] = move
        pairs = []
        i, j = n, m
        while i > 0 or j > 0:
            move = bt.get((i, j), 1 if i > 0 else 2)
            if move == 0:
                pairs.append((i - 1, j - 1))
                i -= 1
                j -= 1
            elif move == 1:
                i -= 1
            else:
                j -= 1
        pairs.reverse()

    matched_w = {i for i, _ in pairs}
    matched_r = {j for _, j in pairs}
    unmatched_w = [i for i in range(n) if i not in matched_w]
    unmatched_r = [j for j in range(m) if j not in matched_r]
    return pairs, unmatched_w, unmatched_r


def analyze_song(song_id, meta, web_data, raw_notes, tempo_info):
    web_seq = web_data['seq']
    shift = meta['shift']
    pairs, unmatched_w, unmatched_r = align_sequences(web_seq, raw_notes, shift)

    if not pairs:
        return {
            'id': song_id,
            'name': meta['name'],
            'rawOnsets': len(raw_notes),
            'webOnsets': len(web_seq),
            'matchedOnsets': 0,
            'error': 'no matched pairs',
        }

    signed_offsets = [web_seq[i]['time'] - raw_notes[j]['t0'] for i, j in pairs]
    align_offset = float(median(signed_offsets))

    onset_errs_ms = []
    early_cutoffs = []
    false_rest_count = 0
    same_pitch_choppy = 0
    same_pitch_total = 0

    raw_to_web = {j: i for i, j in pairs}

    for idx, (i, j) in enumerate(pairs):
        w = web_seq[i]
        r = raw_notes[j]
        err_ms = abs(w['time'] - (r['t0'] + align_offset)) * 1000.0
        onset_errs_ms.append(err_ms)

        web_dur = w['seconds']
        raw_dur = r['dur']
        cut_early_ms = (raw_dur - web_dur) * 1000.0

        web_gap_ms = None
        raw_gap_ms = None
        if idx + 1 < len(pairs):
            ni, nj = pairs[idx + 1]
            if ni == i + 1 and nj == j + 1:
                nw = web_seq[ni]
                nr = raw_notes[nj]
                web_gap_ms = (nw['time'] - (w['time'] + web_dur)) * 1000.0
                raw_gap_ms = (nr['t0'] - r['t1']) * 1000.0
                if web_gap_ms >= 100.0 and raw_gap_ms <= 50.0:
                    false_rest_count += 1
                if nw['m'] == w['m']:
                    same_pitch_total += 1
                    if web_gap_ms >= 80.0 and raw_gap_ms <= 45.0:
                        same_pitch_choppy += 1

        if cut_early_ms >= 80.0:
            early_cutoffs.append({
                'measure': w['measure'],
                'pitch': w['m'],
                'webTime': round(w['time'], 3),
                'webDurMs': round(web_dur * 1000.0, 1),
                'rawDurMs': round(raw_dur * 1000.0, 1),
                'cutEarlyMs': round(cut_early_ms, 1),
                'webGapMs': round(web_gap_ms, 1) if web_gap_ms is not None else None,
                'rawGapMs': round(raw_gap_ms, 1) if raw_gap_ms is not None else None,
            })

    early_cutoffs.sort(key=lambda x: x['cutEarlyMs'], reverse=True)

    # Long rests already present in the original MIDI MELODY track
    long_rests = []
    for k in range(len(raw_notes) - 1):
        r0 = raw_notes[k]
        r1 = raw_notes[k + 1]
        gap_beats = r1['b0'] - r0['b1']
        gap_sec = r1['t0'] - r0['t1']
        if gap_beats >= 2.0 or gap_sec >= 1.0:
            bar_before = web_seq[raw_to_web[k]]['measure'] if k in raw_to_web else None
            bar_after = web_seq[raw_to_web[k + 1]]['measure'] if (k + 1) in raw_to_web else None
            long_rests.append({
                'barBefore': bar_before,
                'barAfter': bar_after,
                'gapBeats': round(gap_beats, 3),
                'gapSec': round(gap_sec, 3),
                'rawStartSec': round(r0['t1'], 3),
                'rawEndSec': round(r1['t0'], 3),
            })

    # Same-grid collision candidates among unmatched raw notes
    collisions = 0
    for j in unmatched_r:
        b = raw_notes[j]['b0']
        if (j > 0 and abs(b - raw_notes[j - 1]['b0']) < 0.125) or (
            j + 1 < len(raw_notes) and abs(raw_notes[j + 1]['b0'] - b) < 0.125
        ):
            collisions += 1

    errs = np.array(onset_errs_ms, dtype=float)
    issues = []
    if early_cutoffs:
        issues.append(f'{len(early_cutoffs)} notes cut >=80ms early vs raw MIDI (gap-close threshold <=1/{meta["grid"]*4} beat leaves short rests)')
    if false_rest_count:
        issues.append(f'{false_rest_count} near-legato raw transitions became >=100ms web rests')
    if same_pitch_choppy:
        issues.append(f'{same_pitch_choppy}/{same_pitch_total} repeated-pitch transitions became choppy (>=80ms gap)')
    if collisions:
        issues.append(f'{collisions} unmatched raw notes near another attack (<0.125 beats, likely grid-slot merge)')
    if tempo_info['tempoEvents'] > 1:
        issues.append(f'multi-tempo MIDI ({tempo_info["tempoEvents"]} events, {tempo_info["minBpm"]}..{tempo_info["maxBpm"]} BPM)')

    return {
        'id': song_id,
        'name': meta['name'],
        'artist': meta['artist'],
        'grid': meta['grid'],
        'shift': shift,
        'tempo': tempo_info,
        'rawOnsets': len(raw_notes),
        'webOnsets': len(web_seq),
        'matchedOnsets': len(pairs),
        'unmatchedRaw': len(unmatched_r),
        'unmatchedWeb': len(unmatched_w),
        'gridCollisions': collisions,
        'medianOnsetDiffMs': round(float(np.median(errs)), 2),
        'p95OnsetDiffMs': round(float(np.percentile(errs, 95)), 2),
        'maxOnsetDiffMs': round(float(np.max(errs)), 2),
        'over80msCount': int(np.sum(errs > 80.0)),
        'earlyCutoff80msCount': len(early_cutoffs),
        'falseRestCount': false_rest_count,
        'samePitchChoppyCount': same_pitch_choppy,
        'longRestCount': len(long_rests),
        'earlyCutoffExamples': early_cutoffs[:15],
        'longRests': long_rests,
        'issues': issues,
    }


def main():
    batch = 'catalog' in sys.argv
    pop_meta = load_pop_meta()
    assert 'pop-330' in pop_meta, 'pop-330 missing from assets/pop.js'

    with lab() as page, zipfile.ZipFile(ARCHIVE) as archive:
        js = page.evaluate
        if batch:
            song_ids = js("() => Wind.library.filter(s => /^pop-\\d+$/.test(s.id)).map(s => s.id)")
        else:
            song_ids = ['pop-330']

        assert 'pop-330' in song_ids, 'pop-330 missing from Wind.library'

        results = []
        for sid in song_ids:
            meta = pop_meta.get(sid)
            if not meta:
                continue
            web_data = js(
                """id => {
                  Wind.app.selectSong(id, false);
                  const a = Wind.app;
                  return {
                    id: a.song.id,
                    bpm: a.song.bpm,
                    meter: a.song.meter,
                    seq: a.player.plan.sequence
                      .filter(s => s.n.m !== null && !s.continued)
                      .map(s => ({
                        m: s.n.m,
                        measure: s.n.measure,
                        beat: s.beat,
                        dur: s.dur,
                        time: s.time,
                        seconds: s.seconds
                      }))
                  };
                }""",
                sid,
            )
            assert web_data['id'] == sid and len(web_data['seq']) > 0
            raw_notes, tempo_info = extract_midi_melody(archive, meta['num'])
            assert len(raw_notes) > 0
            results.append(analyze_song(sid, meta, web_data, raw_notes, tempo_info))

    focus = next(r for r in results if r['id'] == 'pop-330')
    print(f"=== {focus['id']} {focus['name']} ({focus['artist']}) ===")
    print(
        f"Onsets: raw={focus['rawOnsets']}, web={focus['webOnsets']}, matched={focus['matchedOnsets']}, "
        f"unmatchedRaw={focus['unmatchedRaw']} (gridCollisions={focus['gridCollisions']}), unmatchedWeb={focus['unmatchedWeb']}"
    )
    print(
        f"Onset diff (ms): median={focus['medianOnsetDiffMs']}, p95={focus['p95OnsetDiffMs']}, "
        f"max={focus['maxOnsetDiffMs']}, >80ms={focus['over80msCount']}"
    )
    print(
        f"Cutoffs & rests: earlyCutoff(>=80ms)={focus['earlyCutoff80msCount']}, "
        f"falseRests(>=100ms web vs <=50ms raw)={focus['falseRestCount']}, "
        f"samePitchChoppy={focus['samePitchChoppyCount']}"
    )
    print("Top early cutoffs:")
    for ex in focus['earlyCutoffExamples'][:8]:
        print(
            f"  bar {ex['measure']} m={ex['pitch']} t={ex['webTime']}s: "
            f"web={ex['webDurMs']}ms vs raw={ex['rawDurMs']}ms (cut {ex['cutEarlyMs']}ms, "
            f"gap web={ex['webGapMs']}ms raw={ex['rawGapMs']}ms)"
        )
    print(f"Original MIDI long rests ({focus['longRestCount']}):")
    for lr in focus['longRests']:
        print(
            f"  bar {lr['barBefore']}->{lr['barAfter']}: "
            f"{lr['gapBeats']} beats ({lr['gapSec']}s, raw {lr['rawStartSec']}..{lr['rawEndSec']}s)"
        )
    print("Potential issues:", "; ".join(focus['issues']) or "none")

    payload = {'focus': focus}
    if batch:
        by_cut = sorted(results, key=lambda x: x.get('earlyCutoff80msCount', 0), reverse=True)
        by_over80 = sorted(results, key=lambda x: x.get('over80msCount', 0), reverse=True)
        summary = {
            'songs': len(results),
            'medianOfMediansMs': round(float(median(r['medianOnsetDiffMs'] for r in results if 'medianOnsetDiffMs' in r)), 2),
            'totalOver80ms': sum(r.get('over80msCount', 0) for r in results),
            'totalEarlyCutoffs80ms': sum(r.get('earlyCutoff80msCount', 0) for r in results),
            'totalFalseRests': sum(r.get('falseRestCount', 0) for r in results),
            'topEarlyCutoffSongs': [
                {'id': r['id'], 'name': r['name'], 'earlyCutoffs': r['earlyCutoff80msCount'], 'falseRests': r['falseRestCount']}
                for r in by_cut[:15]
            ],
            'topOver80msSongs': [
                {'id': r['id'], 'name': r['name'], 'over80ms': r['over80msCount'], 'maxMs': r['maxOnsetDiffMs']}
                for r in by_over80[:15]
            ],
        }
        payload['summary'] = summary
        payload['catalog'] = [
            {k: v for k, v in r.items() if k not in ('earlyCutoffExamples', 'longRests')}
            for r in results
        ]
        print(f"\n=== Catalog summary ({summary['songs']} songs) ===")
        print(json.dumps(summary, ensure_ascii=False, indent=2))

    REPORT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf8')
    print(f"Saved report to {REPORT}")


if __name__ == '__main__':
    main()
