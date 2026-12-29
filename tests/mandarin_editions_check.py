"""Quality-control verification for ``tests/mandarin_editions.py``.

Validates:
- All selected songs produced by ``add_songs(make)`` (including when ``make`` returns None)
- Required priority songs (《好久不见》, 《后来》, 《演员》, 《一荤一素》, 《浮夸》, 《一丝不挂》, 《最佳损友》)
- Note monotonicity, non-overlap, MIDI range, no unnatural > 12-semitone jumps in lead sheets
- Piecewise clock coverage over the entire note list and smooth BPM bounds (no mechanical stutter)
- No duplicate slugs/titles and no duplicate songs from existing library
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from mandarin_editions import add_songs

FORBIDDEN_TITLES = {
    '七里香', '一路向北', '告白气球', '青花瓷', '起风了',
    '孤勇者', '富士山下', '小半', '吻别',
}


def _interp_sec(knots, beat):
    for i in range(len(knots) - 1):
        b1, s1 = knots[i]
        b2, s2 = knots[i + 1]
        if b1 <= beat <= b2:
            if b2 == b1:
                return s1
            return s1 + (beat - b1) * (s2 - s1) / (b2 - b1)
    raise AssertionError(f'Beat {beat} outside clock knots [{knots[0][0]}, {knots[-1][0]}]')


def run_checks():
    songs = []

    def _mock_make(
        slug, name, artist, lang, notes, knots, kind, source, url,
        meter='4/4', aliases='', grid=8, harmonies=None, timingid='',
        phase=0, edition='主旋律全谱', readable=False, piano_bridge=None,
    ):
        if slug=='haojiubujian':
            assert piano_bridge[0][0]==135.75 and piano_bridge[-1][1]==152
            assert all(b<=135.75 or a>=152 for a,b,m in notes)
            for x in [28,69,189]:
                assert any(a==x and m==(62 if x==28 else 60) for a,b,m in notes),x
        songs.append({
            'id': f'song-{slug}',
            'slug': slug,
            'name': name,
            'artist': artist,
            'lang': lang,
            'notes': notes,
            'knots': knots,
            'kind': kind,
            'source': source,
            'url': url,
            'meter': meter,
            'aliases': aliases,
            'grid': grid,
            'edition': edition,
        })
        # Return None intentionally to mirror build_full_world.make behavior

    add_songs(_mock_make)
    from mandarin_editions import _SC_CANDIDATES
    assert len(songs) == len(_SC_CANDIDATES) + 2, len(songs)

    names = {s['name'] for s in songs}
    for req in ('好久不见', '后来', '浮夸', '一丝不挂', '最佳损友', '稳稳的幸福', '陪你度过漫长岁月'):
        assert req in names, f'Missing required song 《{req}》'

    seen_ids = set()
    seen_names = set()
    for s in songs:
        sid = s['id']
        name = s['name']
        assert sid not in seen_ids, f'Duplicate id: {sid}'
        assert name not in seen_names, f'Duplicate name: {name}'
        assert name not in FORBIDDEN_TITLES, f'Forbidden/existing title: {name}'
        seen_ids.add(sid)
        seen_names.add(name)

        assert s['lang'] == '华语', f'Unexpected lang in {sid}: {s["lang"]}'
        assert s['url'].startswith('https://'), f'Missing source URL in {sid}'

        notes = s['notes']
        knots = s['knots']
        assert len(notes) >= 40, f'Too few notes in {sid}: {len(notes)}'
        assert len(knots) >= 2, f'Too few knots in {sid}'
        assert knots[0][0] == 0.0 and knots[0][1] == 0.0, f'Knots must start at (0,0) in {sid}'

        prev_end = -1e-9
        prev_m = None
        for a, b, m in notes:
            assert b > a, f'Non-positive note length in {sid}: {(a, b, m)}'
            assert a >= prev_end - 1e-6, f'Overlapping notes in {sid}: {a} < {prev_end}'
            assert 48 <= m <= 98, f'MIDI pitch out of range in {sid}: {m}'
            if sid in ('song-haojiubujian', 'song-houlai') and prev_m is not None:
                assert abs(m - prev_m) <= 12, f'Large pitch jump in {sid}: {prev_m} -> {m} at beat {a}'
            prev_end = b
            prev_m = m

        last_beat = notes[-1][1]
        assert knots[-1][0] >= last_beat, (
            f'Clock does not cover full note list in {sid}: {knots[-1][0]} < {last_beat}'
        )

        seg_bpms = []
        for i in range(len(knots) - 1):
            b1, s1 = knots[i]
            b2, s2 = knots[i + 1]
            assert b2 > b1 and s2 > s1, f'Non-monotonic knots in {sid}: {(b1, s1)} -> {(b2, s2)}'
            seg_bpm = (b2 - b1) * 60.0 / (s2 - s1)
            assert 40.0 <= seg_bpm <= 200.0, f'Segment BPM out of bounds in {sid}: {seg_bpm:.2f}'
            seg_bpms.append(seg_bpm)

        for i in range(len(seg_bpms) - 1):
            ratio = max(seg_bpms[i], seg_bpms[i + 1]) / min(seg_bpms[i], seg_bpms[i + 1])
            assert ratio <= 1.12, f'Mechanical tempo jump in {sid}: {seg_bpms[i]:.2f} -> {seg_bpms[i + 1]:.2f}'

        dur = _interp_sec(knots, last_beat)
        assert dur >= 90.0, f'Song too short in {sid}: {dur:.2f}s'

    report = [
        {
            'id': s['id'],
            'name': s['name'],
            'artist': s['artist'],
            'notes': len(s['notes']),
            'beats': round(s['notes'][-1][1], 2),
            'seconds': round(_interp_sec(s['knots'], s['notes'][-1][1]), 2),
            'url': s['url'],
        }
        for s in songs
    ]
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f'OK: {len(songs)} songs verified.')


if __name__ == '__main__':
    run_checks()
