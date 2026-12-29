"""Mandarin song expansion module for 听风口琴 (Wind Harmonica).

Exposes ``add_songs(make)`` with the same ``make(...)`` signature as
``tests/build_full_world.py``.
"""

from __future__ import annotations

import statistics
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

_DEGREE_OFFSETS = {
    '1': 0, '2': 2, '3': 4, '4': 5, '5': 7, '6': 9, '7': 11,
}


def _split_beat(beat_str: str) -> list[str]:
    """Split a beat string into tokens: ``[0-7-]`` + optional ``,`` or ``'``."""
    tokens: list[str] = []
    i = 0
    n = len(beat_str)
    while i < n:
        ch = beat_str[i]
        if ch not in '01234567-':
            raise ValueError(f'Unexpected char {ch!r} in beat {beat_str!r}')
        i += 1
        if i < n and beat_str[i] in (",", "'"):
            if ch in '0-':
                raise ValueError(f'Octave mark on {ch!r} in beat {beat_str!r}')
            tokens.append(ch + beat_str[i])
            i += 1
        else:
            tokens.append(ch)
    return tokens


def _token_midi(tok: str, root: int) -> int | None:
    if tok == '0':
        return None
    deg = tok[0]
    if deg not in _DEGREE_OFFSETS:
        raise ValueError(f'Unknown degree {tok!r}')
    octave = 0
    if len(tok) == 2:
        octave = -12 if tok[1] == ',' else 12
    return root + octave + _DEGREE_OFFSETS[deg]


def parse_lead_sheet(
    bars_text: str, root: int = 60, beats_per_bar: int = 4
) -> list[tuple[float, float, int]]:
    """Parse bar-separated lead-sheet notation into ``(start_beat, end_beat, midi)``."""
    notes: list[list] = []
    cur = Fraction(0)
    for raw_bar in bars_text.strip().split('|'):
        bar = raw_bar.strip()
        if not bar:
            continue
        beats = bar.split()
        if len(beats) != beats_per_bar:
            raise ValueError(f'Expected {beats_per_bar} beats in bar {bar!r}, got {len(beats)}')
        for beat_str in beats:
            tokens = _split_beat(beat_str)
            n = len(tokens)
            if n not in (1, 2, 3, 4):
                raise ValueError(f'Invalid beat subdivision {beat_str!r} -> {tokens}')
            step = Fraction(1, n)
            for tok in tokens:
                if tok == '-':
                    if not notes:
                        raise ValueError(f'Tie "-" with no preceding note in {beat_str!r}')
                    if notes[-1][1] != cur:
                        raise ValueError(f'Tie after rest at {cur} in {bar}')
                    notes[-1][1] = cur + step
                elif tok == '0':
                    pass
                else:
                    midi = _token_midi(tok, root)
                    if midi is not None:
                        notes.append([cur, cur + step, midi])
                cur += step
    return [(float(a), float(b), m) for a, b, m in notes]


def _pad_knots(knots: list[tuple[float, float]], end_beat: float, bpm: float) -> list[tuple[float, float]]:
    out = [(round(float(b), 4), round(float(s), 4)) for b, s in knots]
    last_b, last_s = out[-1]
    target_b = max(end_beat + 1000.0, last_b + 1000.0)
    out.append((round(target_b, 4), round(last_s + (target_b - last_b) * 60.0 / bpm, 4)))
    return [list(pair) for pair in out]


# ---------------------------------------------------------------------------
# 1. 《好久不见》陈奕迅 (longtime.jpg + sync-16.json)
# ---------------------------------------------------------------------------
def _build_haojiubujian(make):
    sec_a = (
        "5, 43 - 0 | 32 7,1 - 0 | 01 65 32 -1 | 2 - 0 0 | "
        "5, 43 - 05, | 1 1-21 - 005,5, | 6, 4 3 53 | 2 - 0 0"
    )
    sec_bc = (
        "05, 4-33 - 0 | 32 2-11 - 0 | 05 65 32 -1 | 2 - 0 0 | "
        "5, 43 2 -4 | 51 2-11 - 006,7, | 1 36 - 21 | - - 0 0003 | "
        "53 53 23 -5 | 32 1 0 0 | 06 65 35 -3 | 2 - 0 0001 | "
        "21 21 6, 0 | 65 23 - -3 | 2 - 21 16, | 2 - 0 0003 | "
        "53 53 23 5 | 32 1 0 0 | 06 65 53 1 | 2 - 0 0001 | "
        "21 21 6, 0 | 65 23 - 03 | 21 16, - 0012 | 3 -5 321- - | "
        "0 0 36, -2"
    )
    ending_1 = '1 - - ---0' + ' | 0 0 0 0'*4
    piano = parse_lead_sheet('0 0 0 0001 | 5 - -1 21 | 23 1 - -1 | 6 - -1 21 | 1 7, 5, 4,')
    bridge = [(x+132, y+132, m) for x,y,m in piano]
    assert bridge[0][0]==135.75 and bridge[-1][1]==152
    # The upper written line after the last sustained tonic is the piano
    # coda. The singer ends on 1. Never append those notes as a vocal leap.
    ending_2 = '1 - - -'

    full_score = ' | '.join([sec_a, sec_bc, ending_1, sec_bc, ending_2])
    notes = parse_lead_sheet(full_score, root=60, beats_per_bar=4)
    assert notes[-1][:2] == (252., 256.)

    # Main vocal begins at 14.49s, back at the repeat at ~139.8s, the
    # concluding syllable at about 224s. Smooth macro-anchors, not word warping.
    knots = _pad_knots([
        (0.0, 0.0), (64.0, 53.30), (152.0, 125.31),
        (184.0, 151.79), (252.0, 209.65),
    ], notes[-1][1], 73.5)

    make(
        'haojiubujian',
        '好久不见',
        '陈奕迅',
        '华语',
        notes,
        knots,
        'section',
        '按简谱与原唱乐段展开，第一次结尾的弱起和四小节间奏由钢琴接奏，保留末句，省略器乐尾奏。',
        'https://github.com/Flame-shi/musical-notation',
        meter='4/4',
        aliases='好久不見|Hao Jiu Bu Jian|Eason Chan', piano_bridge=bridge,
        grid=12,
    )


# ---------------------------------------------------------------------------
# 2. 《后来》刘若英 (later-vocal.jpg + sync-24.json)
# ---------------------------------------------------------------------------
def _build_houlai(make):
    pickup = "0 0 0 3'-2'1'"
    chorus = (
        "1' -1' 1'2' 3'4' | 3' -3' 2'-1'2' --77 | "
        "1' -667 1' 1'2' | 3'-77 - - 1'-76 | "
        "6 --5'6' 5'4' 3'4' | 5' -7 1' --4'3' | 4' --4'4' 3'2' 1'7"
    )
    ending = "2'1'-- - - -"
    verse_a = (
        "0 1'-71' - 3-45 | - - - - | 0 6-66 -5 46 | 5-23 - - - | "
        "4 -5 5 -3 | 5 -6 6 - | 0 46 61' --2'2' | 76 65 - - | "
        "0 1'-71' -1' 34 | 5 - 65 43 | 4 --34 55 5-54 | 55 - - - | "
        "0 67 1'1' 1'2' | 3' -3' 4'3' 2'1' | 2' 066 7 71'2' | 2'1'-- - - -"
    )
    verse_b = (
        "0 1'-71' 1' 3-45 | - - - - | 0 6-66 -5 46 | 52 3 - 03 | "
        "44 45 5 -3 | 5 --56 6 - | 0 46 61' 1'2' | 76 65 - - | "
        "01' 71' 1'1' 34 | 5 - 65 43 | 4 --34 55 5-54 | 55 - - - | "
        "0 67 1'1' 1'2' | 3' -3' 4'3' 2'1' | 2' --66 7 71'2' | 2'1' - - 0066"
    )
    bridge = (
        "4'3' 4'1' 7 -666 | 5'4' 5'4' 3' 3'3'3'2' | "
        "1' -667 1'6 1'3' | 3'-2'2' - - 3'-2'1'"
    )
    interlude = ' | '.join(['0 0 0 0'] * 7 + ['0 0 0 0066'])
    outro = ("5 -1' 1'5 55' | 4'3' 4' - 4'-1'1' | 4'-4'4' - 4' 4'3'2' | 1'1'-1' - - -")
    full_score = ' | '.join([pickup, chorus, ending, verse_a, verse_b, bridge,
        chorus, ending, interlude, bridge, chorus, "2'1'-- - - 3'-2'1'", chorus, ending, outro])
    notes = parse_lead_sheet(full_score, root=60, beats_per_bar=4)
    assert notes[-1][1] == 340
    # First verse, bridge, instrumental gap, two refrains, last line.
    knots = _pad_knots([(0.,0.),(36.,28.8),(164.,131.2),(212.,169.6),(244.,195.2),
                        (292.,233.6),(324.,259.2),(340.,272.)], notes[-1][1], 75.0)

    make(
        'houlai',
        '后来',
        '刘若英',
        '华语',
        notes,
        knots,
        'section',
        '按简谱与原唱乐段展开，保留间奏和尾句，省略尾奏乐器声部。',
        'https://github.com/Flame-shi/musical-notation',
        meter='4/4',
        aliases='後來|Hou Lai|Rene Liu',
        grid=12,
    )


# ---------------------------------------------------------------------------
# 3. SongComposer candidates calibrated with synced anchor timestamps
# ---------------------------------------------------------------------------
_SC_CANDIDATES = [
    (4937, 23, 'yanyuan', '演员', '薛之谦', '演員|Yan Yuan|Joker Xue', '4/4'),
    (20339, 26, 'yihunyisu', '一荤一素', '毛不易', '一葷一素|Yi Hun Yi Su|Mao Buyi', '4/4'),
    (21031, 27, 'fukua', '浮夸', '陈奕迅', '浮誇|Fu Kua|Eason Chan', '4/4'),
    (20947, 35, 'yisibugua', '一丝不挂', '陈奕迅', '一絲不掛|Yi Si Bu Gua|Eason Chan', '4/4'),
    (20827, 42, 'zuijiasunyou', '最佳损友', '陈奕迅', '最佳損友 粤语', '4/4'),
    (20935, 45, 'putaochengshushi', '葡萄成熟时', '陈奕迅', '葡萄成熟時 粤语', '4/4'),
    (20944, 47, 'tuofeilun', '陀飞轮', '陈奕迅', '陀飛輪 粤语', '4/4'),
    (10277, 49, 'yinweiaiqing', '因为爱情', '王菲、陈奕迅', '因為愛情 Faye Wong Eason Chan 将爱情进行到底', '4/4'),
    (20959, 91, 'wenwendexingfu', '稳稳的幸福', '陈奕迅', '穩穩的幸福', '4/4'),
    (21040, 92, 'peiniduguo', '陪你度过漫长岁月', '陈奕迅', '陪你度過漫長歲月 陪安东尼度过漫长岁月', '4/4'),
    (18177, 57, 'hua', '画', '邓紫棋', '畫 G.E.M.', '4/4'),
    (20440, 60, 'xiangwo', '像我这样的人', '毛不易', '像我這樣的人', '4/4'),
    (20348, 62, 'wuwen', '无问', '毛不易', '無問 无问西东', '4/4'),
    (8487, 73, 'mengyichang', '梦一场', '那英', '夢一場', '4/4'),
    (2307, 103, 'tianheihei', '天黑黑', '孙燕姿', '孫燕姿 天黑黑', '4/4'),
]


def _pick_best_match(rec, sync_id: int):
    from vocal_pairs import matching, synced

    best = None
    best_score = -1.0
    for _, row, lines in synced(sync_id):
        if not 145 <= (row.get('duration') or 0) <= 450:
            continue
        if sync_id == 57 and '重生版' not in row['trackName']:
            continue
        if any(tag in row['trackName'].lower() for tag in ('remix','live','翻唱','演唱会','伴奏','加速','慢速')):
            continue
        m = matching(rec, lines)
        if m and m.get('score', 0.0) > best_score:
            best_score = m['score']
            best = m
    return best


def _build_from_songcomposer(make, rec, sync_id, slug, name, artist, aliases, meter):
    matched = _pick_best_match(rec, sync_id)
    if not matched:
        raise ValueError(f'No synced match for {slug} ({sync_id})')

    if matched['vocal'] < .92 or matched['lines'] < .9:
        raise ValueError(f'Unverified verses in {slug}')
    raw_notes = matched.get('notes') or []
    anchors = matched.get('anchors') or []
    score_val = matched.get('score', 0.0)
    if len(raw_notes) < 40 or len(anchors) < 8 or score_val < 0.9:
        raise ValueError(f'Low quality match for {slug}: notes={len(raw_notes)}, anchors={len(anchors)}, score={score_val}')

    notes = [[float(a), float(b), int(m)] for a, b, m in raw_notes if b > a]
    if len(notes) < 40:
        raise ValueError(f'Too few valid notes for {slug}')

    clean_anchors = []
    for b, s, idx in anchors:
        if not clean_anchors or (b > clean_anchors[-1][0] + 0.5 and s > clean_anchors[-1][1] + 0.25):
            clean_anchors.append([float(b), float(s), int(idx)])
    if len(clean_anchors) < 8:
        raise ValueError(f'Too few monotonic anchors for {slug}')

    # Estimate global tempo from normal phrase segments (filtering out interlude gaps)
    bpms = []
    for i in range(len(clean_anchors) - 1):
        b1, s1, _ = clean_anchors[i]
        b2, s2, _ = clean_anchors[i + 1]
        db, ds = b2 - b1, s2 - s1
        if db >= 2.0 and ds >= 0.8:
            cand_bpm = db * 60.0 / ds
            if 40.0 <= cand_bpm <= 200.0:
                bpms.append(cand_bpm)
    if len(bpms) < 4:
        raise ValueError(f'Insufficient tempo segments for {slug}')

    bpms_sorted = sorted(bpms)
    median_bpm = statistics.median(bpms_sorted[len(bpms_sorted) // 4:])
    if not (45.0 <= median_bpm <= 190.0):
        raise ValueError(f'Median BPM out of range for {slug}: {median_bpm}')

    # Insert real interlude rest beats where SongComposer truncated long gaps (> 3.5s)
    beat_shift = 0.0
    shifted_anchors = []
    prev_idx = -1
    for i, (b, s, idx) in enumerate(clean_anchors):
        if i > 0 and idx > prev_idx and idx < len(notes):
            prev_b, prev_s, _ = clean_anchors[i - 1]
            exp_dt = (b - prev_b) * 60.0 / median_bpm
            act_dt = s - prev_s
            if act_dt - exp_dt > 3.5:
                extra_beats = round((act_dt - exp_dt) * median_bpm / 60.0)
                if extra_beats >= 2:
                    for n in notes[idx:]:
                        n[0] += extra_beats
                        n[1] += extra_beats
                    beat_shift += extra_beats
        prev_idx = idx
        shifted_anchors.append((b + beat_shift, s))

    # Build smooth macro knots (spaced >= 24 beats, clamped to +-5% of median_bpm)
    # so playback never stutters mechanically at phrase boundaries.
    b0, s0 = shifted_anchors[0]
    t0 = max(0.0, s0 - b0 * 60.0 / median_bpm)
    knots = [(0.0, 0.0)]
    for b, s in shifted_anchors:
        rel_s = s - t0
        prev_b, prev_s = knots[-1]
        if b < prev_b + 24.0:
            continue
        db = b - prev_b
        min_ds = db * 60.0 / (median_bpm * 1.05)
        max_ds = db * 60.0 / (median_bpm * 0.95)
        ds = min(max(rel_s - prev_s, min_ds), max_ds)
        knots.append((round(b, 4), round(prev_s + ds, 4)))

    # Ensure last anchor is represented if far from last knot
    last_b, last_s = shifted_anchors[-1]
    if last_b > knots[-1][0] + 4.0:
        prev_b, prev_s = knots[-1]
        db = last_b - prev_b
        min_ds = db * 60.0 / (median_bpm * 1.05)
        max_ds = db * 60.0 / (median_bpm * 0.95)
        ds = min(max((last_s - t0) - prev_s, min_ds), max_ds)
        knots.append((round(last_b, 4), round(prev_s + ds, 4)))

    if knots[-1][1] < 90.0:
        raise ValueError(f'Song too short for {slug}: {knots[-1][1]}s')

    # Ensure strictly non-overlapping notes
    final_notes = []
    for a, b, m in notes:
        a = round(a, 6)
        b = round(b, 6)
        if final_notes and a < final_notes[-1][1]:
            if a > final_notes[-1][0]:
                final_notes[-1] = (final_notes[-1][0], a, final_notes[-1][2])
            else:
                continue
        if b > a:
            final_notes.append((a, b, m))

    if len(final_notes) < 40:
        raise ValueError(f'Too few non-overlapping notes for {slug}')

    full_knots = _pad_knots(knots, final_notes[-1][1], median_bpm)
    if sync_id == 57:
        aliases += ' 重生版'
    make(
        slug,
        name,
        artist,
        '华语',
        final_notes,
        full_knots,
        'section',
        f'SongComposer 配对旋律 #{rec[0]} · ' + ('重生版。' if sync_id == 57 else '') + f'参照原唱的 {len(shifted_anchors)} 处乐句时间校准速度与间奏。',
        'https://huggingface.co/datasets/Mar2Ding/songcompose_data',
        meter=meter,
        aliases=aliases,
        grid=16, edition='全曲改编', readable=True,
    )


def add_songs(make):
    """Add verified Mandarin complete editions using ``make(...)``."""
    _build_haojiubujian(make)
    _build_houlai(make)

    from vocal_pairs import records

    wanted = {c[0] for c in _SC_CANDIDATES}
    recs = {r[0]: r for r in records() if r[0] in wanted}

    for rec_id, sync_id, slug, name, artist, aliases, meter in _SC_CANDIDATES:
        rec = recs.get(rec_id)
        if rec is None:
            raise KeyError(f'Missing SongComposer record {rec_id} for {name}')
        _build_from_songcomposer(make, rec, sync_id, slug, name, artist, aliases, meter)
