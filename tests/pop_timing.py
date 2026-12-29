"""Audit the published POP909 JS clocks, legato curation, voiceTiming and piano backing.

Cross-checks retained pop-* tracks against tests/pop-selection.txt,
tests/results/curated-pop.json, tests/results/pop-source.zip (MELODY MIDI +
beat_midi.txt + beat_audio.txt), and tests/results/before-full/ baselines.
No network or browser required.
"""
import base64
from collections import Counter
import io
import json
from pathlib import Path
import subprocess
import sys
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'tests/results'
BEFORE_FULL = RESULTS / 'before-full'
sys.path.insert(0, str(RESULTS / 'musicdeps'))
import mido


def load_js_assignment(path, key):
    raw = path.read_text('utf8').split(f'window.Wind.{key}=', 1)[1]
    body = raw.split(';\n', 1)[0].strip(';\r\n ')
    return json.loads(body)


def rendered():
    """Read actual notation with Wind and verify full, scaled, partial and voice-timed clocks."""
    code = """
    global.window=global;
    const assert=require("node:assert/strict");
    for(const f of ["core","rhythm","library","assets/pop","catalog","assets/jay","easybook",
      "assets/world","assets/editions","collections","assets/pop-timing","timing","playback"])
      require("./"+f+".js");
    const W=Wind,T=W.timing,results={};
    const same=(x,y,id)=>assert.ok(Math.abs(x-y)<1e-7,id+" "+x+" != "+y);
    for(const song of W.library.filter(s=>s.pop)){
      const {id,bpm}=song;
      const ns=W.parse(song.src,song.root,song.meter),seq=ns.map((n,i)=>({n,i,beat:n.beat}));
      const end=T.count(ns),data=T.record(song);
      assert.ok(T.validate(data,ns),id);
      assert.equal(data[0],bpm,id);
      assert.equal(T.info(song).type,data[1],id);
      const lastBeat=data[2].at(-1)[0];
      assert.ok(lastBeat+1e-7>=end&&lastBeat-end<=4+1e-7,id+" end "+lastBeat+" vs "+end);
      const clock=T.make(seq,end,{song,bpm});
      const slower=T.make(seq,end,{song,bpm:bpm*.75});
      const attacks=[];
      let last=-1;
      for(const n of ns){
        const s=clock.at(n.beat);
        assert.ok(s>last,id);
        same(clock.beat(s),n.beat,id);
        same(slower.at(n.beat)*.75,s,id);
        same(s+clock.span(n.beat,n.len),clock.at(n.beat+n.len),id);
        if(n.m!==null&&!n.hold)attacks.push([n.beat,n.m,s]);
        last=s;
      }
      same(clock.total,clock.at(end),id);
      const a=Math.floor(ns.length*.32),b=Math.floor(ns.length*.72);
      const left=ns[a].beat,right=ns[b].beat;
      const part=seq.slice(a,b).map(x=>({...x,beat:x.beat-left}));
      const ab=T.make(part,right-left,{song,bpm});
      same(ab.total,clock.at(right)-clock.at(left),id);
      for(const n of part)same(ab.at(n.beat),clock.at(n.n.beat)-clock.at(left),id);

      const plan=W.sound.timeline(ns,{song,bpm,meter:song.meter,pickup:song.pickup});
      const solo=plan.sequence.filter(x=>x.n.m!==null&&!x.continued);
      assert.equal(solo.length,attacks.length,id+" solo count");
      let prevPlay=-1;
      for(let i=0;i<solo.length;i++){
        const x=solo[i],pt=x.playTime??x.time,ps=x.playSeconds??x.seconds;
        const limit=solo[i+1]?(solo[i+1].playTime??solo[i+1].time):plan.clock.total;
        assert.ok(Number.isFinite(pt)&&Number.isFinite(ps)&&ps>0,id+" play finite");
        assert.ok(pt>prevPlay,id+" play monotonic");
        assert.ok(pt+ps<=limit+1e-6,id+" play overlap");
        prevPlay=pt;
      }

      const former=W.formerLengths?.[id];
      let formerEnd=null;
      if(former){
        const [fGrid,b64]=former,raw=Buffer.from(b64,"base64");
        assert.ok(fGrid>0&&raw.length>0,id+" formerLengths");
        let sum=0;
        for(const v of raw){assert.ok(v>0,id+" former zero");sum+=v;}
        formerEnd=sum/fGrid;
      }
      results[id]={attacks,end,total:clock.total,data,formerEnd,voiced:Boolean(W.voiceTiming?.[id])};
    }
    for(const k of Object.keys(W.voiceTiming||{}))assert.ok(results[k],k+" orphan voiceTiming");
    for(const k of Object.keys(W.popTiming||{}))assert.ok(results[k],k+" orphan popTiming");
    const libraryIds=W.library.map(s=>s.id);
    const backingExpected=W.library.filter(s=>s.pop||s.id.startsWith("jay-")).map(s=>s.id);
    process.stdout.write(JSON.stringify({results,libraryIds,backingExpected}));
    """
    return json.loads(subprocess.check_output(['node', '-e', code], cwd=ROOT))


def source_notes(midi, offset, grid, shift):
    track = next(t for t in midi.tracks if t.name.strip().upper() == 'MELODY')
    active, notes, raw_count = {}, {}, 0
    ticks = 0
    for msg in track:
        ticks += msg.time
        if msg.type == 'note_on' and msg.velocity:
            active[msg.note] = ticks
        elif msg.type in ('note_on', 'note_off') and msg.note in active:
            t0 = active.pop(msg.note)
            if ticks <= t0:
                continue
            raw_count += 1
            x = round((t0 / midi.ticks_per_beat - offset) * grid)
            y = max(x + 1, round((ticks / midi.ticks_per_beat - offset) * grid))
            if x not in notes or notes[x][0] < msg.note + shift:
                notes[x] = (msg.note + shift, y)
    first = min(notes)
    return (np.array([[(x - first) / grid, notes[x][0]] for x in sorted(notes)]),
            offset + first / grid, (notes[max(notes)][1] - first) / grid, raw_count - len(notes))


def audit_entry(archive, row, item, report, curated_entry, old_timing):
    sid, grid = row[0], row[10]
    key = 'pop-' + sid
    title = report['name']
    if sid == '203':
        assert title == '初爱【原版】'
        title = '初爱'
    assert row[1] == curated_entry['name'] == title, (key, row[1], curated_entry['name'])
    directory = 'POP909-Dataset-master/POP909/' + sid + '/'

    def read(name):
        return io.BytesIO(archive.read(directory + name))

    midi = mido.MidiFile(file=read(sid + '.mid'))
    ref = np.loadtxt(read('beat_midi.txt'))
    audio = np.loadtxt(read('beat_audio.txt'))[:, 0]
    speed = {}
    for tr in midi.tracks:
        tick = 0
        for msg in tr:
            tick += msg.time
            if msg.type == 'set_tempo':
                speed[tick / midi.ticks_per_beat] = msg.tempo
    downbeats = np.flatnonzero(ref[:, 2] > .5)
    offset = ref[0, 0] / (speed[0] / 1e6) + (int(downbeats[0]) if len(downbeats) else 0)
    notes, start, length, same_tick = source_notes(midi, offset, grid, row[8])
    played = np.asarray(item['attacks'])

    unison_red = int(curated_entry.get('unisonReductions', 0))
    end_ext = float(curated_entry.get('endExtension', 0.0))
    assert len(played) == row[12] == curated_entry['notesTotal'], key
    # The source reader already keeps the highest note per tick. Do not
    # subtract simultaneous attacks twice or swallow subsequent unisons.
    assert same_tick == unison_red, (key, same_tick, unison_red)
    assert len(played) == len(notes) and np.max(np.abs(played[:, :2]-notes)) < 1e-7, key
    assert abs(start - report['startBeat']) < 1e-7, key
    if item['formerEnd'] is not None:
        assert abs(item['formerEnd'] - length) < 1e-7, (key, item['formerEnd'], length)

    last_delta = 0.0
    for edit_idx, _, old_g, new_g in curated_entry.get('edits', ()):
        if edit_idx == curated_entry['notesTotal'] - 1:
            last_delta = (new_g - old_g) / grid
    expected_score_end = length + last_delta
    assert abs(expected_score_end - item['end']) < 1e-7, (key, expected_score_end, item['end'])
    assert abs(max(0.0, last_delta) - end_ext) < 1e-7, (key, last_delta, end_ext)

    # Independently integrate each clipped interval using mido.tick2second.
    bpm, source, pairs = item['data']
    assert bpm == old_timing[0] == report['bpm'], key
    assert source == old_timing[1] == report['source'] == curated_entry['quality'], key
    if end_ext == 0.0:
        assert pairs == old_timing[2], key
    else:
        assert pairs[:-1] == old_timing[2], key

    points = np.array(pairs, dtype=float)
    boundaries = [start] + sorted(b for b in speed if start + 1e-8 < b < start + length - 1e-8)
    boundaries.append(start + length)
    secs = []
    for left, right in zip(boundaries, boundaries[1:]):
        tempo = speed[max(b for b in speed if b <= left + 1e-8)]
        secs.append(mido.tick2second((right - left) * midi.ticks_per_beat,
                                    midi.ticks_per_beat, tempo))
    assert abs(sum(secs) - report['midiSeconds']) < 1e-7, key
    for mark in report['corrections']:
        j = mark['segment']
        assert source == 'audio' and mark['audioBeats'] >= 40, key
        assert abs(mark['toBpm'] / mark['fromBpm'] - 1) < .015, key
        assert boundaries[j + 1] - boundaries[j] >= 48, key
        # Check the recording independently, using first and last quintiles.
        begin = report['startSeconds'] + sum(secs[:j])
        selected = audio[(audio > begin + 1) & (audio < begin + secs[j] - 1)]
        width = len(selected) // 5
        unit = np.median(np.diff(selected)) * mark['fromBpm'] / 60
        units = [1 / 3, .5, 2 / 3, .75, 1, 4 / 3, 1.5, 2]
        unit = min(units, key=lambda k: abs(k - unit))
        duration = np.median(selected[-width:] - selected[:width])
        measured = 60 * (len(selected) - width) * unit / duration
        assert abs(measured - mark['toBpm']) < abs(measured - mark['fromBpm']), key
        secs[j] = (boundaries[j + 1] - boundaries[j]) * 60 / mark['toBpm']

    base_beats = np.array(boundaries) - start
    base_expected = np.r_[0, np.cumsum(secs)]
    if end_ext > 0.0:
        tail_slope = (base_expected[-1] - base_expected[-2]) / (base_beats[-1] - base_beats[-2])
        full_beats = np.r_[base_beats, length + end_ext]
        full_expected = np.r_[base_expected, base_expected[-1] + end_ext * tail_slope]
    else:
        full_beats = base_beats
        full_expected = base_expected

    assert points.shape == (len(full_beats), 2), (key, points.shape, len(full_beats))
    assert np.max(np.abs(points[:, 0] - full_beats)) < 1e-7, key
    assert np.max(np.abs(points[:, 1] - full_expected)) < 1e-5, key
    expected_total = float(np.interp(item['end'], full_beats, full_expected))
    assert abs(expected_total - item['total']) < 1e-5, (key, expected_total, item['total'])
    assert abs(item['total'] - curated_entry['total']) < 0.002, (key, item['total'], curated_entry['total'])
    assert abs(bpm - 60 * length / base_expected[-1]) <= .500001, key

    expected_time = np.interp(played[:, 0], points[:, 0], full_expected)
    error = float(np.max(np.abs(played[:, 2] - expected_time)))
    assert error < 1e-5, key

    # An independent 8-interval check also includes failed and ambiguous
    # windows, unlike the 10-interval inlier diagnostic in the build report.
    recorded = audio - report['startSeconds']
    x = np.interp(recorded[(recorded >= 0) & (recorded <= base_expected[-1])],
                  points[:, 1], points[:, 0])
    pace = (x[8:] - x[:-8]) / 8
    units = np.array([1 / 3, .5, 2 / 3, .75, 1, 4 / 3, 1.5, 2])
    rel = np.min(np.abs(pace[:, None] / units - 1), axis=1)
    if source == 'audio':
        assert np.median(rel) < .012 and np.mean(rel < .025) > .82, key
    else:
        assert source == 'midi' and not report['corrections'], key
    return len(played), error, float(np.median(rel)), float(np.mean(rel < .025))


def check_backing(library_ids, backing_expected):
    def unpack(encoded):
        data = iter(base64.b64decode(encoded))

        def integer():
            value, shift = 0, 0
            while True:
                byte = next(data)
                value += (byte & 127) << shift
                if byte < 128:
                    return value
                shift += 7

        rows, pos = [], 0
        while True:
            try:
                pos += integer()
            except StopIteration:
                return rows
            rows.append((pos, integer(), next(data), next(data)))

    after = load_js_assignment(ROOT / 'assets/backing.js', 'pianoParts')
    before = load_js_assignment(BEFORE_FULL / 'backing.js', 'pianoParts')

    expected_set = set(backing_expected)
    lib_set = set(library_ids)
    assert set(after.keys()) == expected_set, (
        f'pianoParts mismatch: missing={expected_set - after.keys()}, extra={after.keys() - expected_set}'
    )
    assert set(after.keys()).issubset(lib_set), f'Orphan pianoParts not in W.library: {after.keys() - lib_set}'

    for key, enc in after.items():
        assert key in before and enc == before[key], f'Accompaniment misbound or altered for {key}'
        events = unpack(enc)
        assert len(events) > 0, f'Empty pianoParts for {key}'
        for pos, dur, pitch, vel in events:
            assert pos >= 0 and dur > 0 and 0 <= pitch <= 127 and 0 < vel <= 127, (key, pos, dur, pitch, vel)

    if 'pop-216' in after:
        changed = unpack(after['pop-216'])
        assert len(changed) == 1326
        assert [v[1] for v in changed[:4]] == [53, 54, 56, 1]
        previous = RESULTS / 'pop-timing-backing-before.js'
        if previous.exists():
            prev_parts = load_js_assignment(previous, 'pianoParts')
            assert [k for k in after if prev_parts.get(k) != after[k]] == ['pop-216']
            old = unpack(prev_parts['pop-216'])
            assert len(old) == len(changed)
            for (x, d, m, v), new in zip(old, changed):
                assert (max(0, x - 6), d - max(0, 6 - x), m, v) == new
    return len(after)


def main():
    wanted = set((ROOT / 'tests/pop-selection.txt').read_text('utf8').split())
    assert len(wanted) >= 150, f'Unexpectedly small pop-selection.txt: {len(wanted)}'
    wanted_ids = {'pop-' + s for s in wanted}

    curated = json.loads((RESULTS / 'curated-pop.json').read_text('utf8'))
    report = json.loads((RESULTS / 'pop-timing.json').read_text('utf8'))
    old_timings = load_js_assignment(BEFORE_FULL / 'pop-timing.js', 'popTiming')

    rows = [json.loads(s[:-1]) for s in (ROOT / 'assets/pop.js').read_text('utf8').splitlines()
            if s.startswith('[')]
    assert {r[0] for r in rows} == wanted, (wanted - {r[0] for r in rows}, {r[0] for r in rows} - wanted)
    assert len(rows) == len(wanted)
    assert set(curated.keys()) == wanted_ids, (wanted_ids ^ set(curated.keys()))

    bundle = rendered()
    records = bundle['results']
    assert set(records.keys()) == wanted_ids, (wanted_ids ^ set(records.keys()))
    expected = {r['id']: r for r in report['details']}
    assert wanted_ids.issubset(expected.keys())

    verified_backing = check_backing(bundle['libraryIds'], bundle['backingExpected'])

    spot_checks = [('114', 64), ('252', 125), ('330', 79), ('386', 197)]
    matched_spots = 0
    for sid, bpm in spot_checks:
        key = 'pop-' + sid
        if key in records:
            assert records[key]['data'][0] == bpm, (key, records[key]['data'][0], bpm)
            matched_spots += 1
    assert matched_spots >= 3
    if 'pop-252' in records:
        assert len(records['pop-252']['data'][2]) >= 20

    counts = Counter()
    errors, audio_medians, inliers = [], [], []
    with zipfile.ZipFile(RESULTS / 'pop-source.zip') as archive:
        for row in rows:
            key = 'pop-' + row[0]
            count, err, median, coverage = audit_entry(
                archive, row, records[key], expected[key], curated[key], old_timings[key]
            )
            source = records[key]['data'][1]
            counts['attacks'] += count
            counts[source] += 1
            if records[key]['voiced']:
                counts['voiced'] += 1
            errors.append(err)
            if source == 'audio':
                audio_medians.append(median)
                inliers.append(coverage)

    assert counts['audio'] + counts['midi'] == len(rows)
    assert counts['audio'] >= int(len(rows) * 0.9), counts
    result = dict(
        counts,
        songs=len(rows),
        pianoPartsVerified=verified_backing,
        maxClockErrorSeconds=max(errors),
        worstSongMedianRelativeAudioError=max(audio_medians),
        weakestAudioInliers=min(inliers),
    )
    (RESULTS / 'pop-timing-check.json').write_text(json.dumps(result, indent=2), 'utf8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    main()
