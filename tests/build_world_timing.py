"""Generate per-score seconds from the exact Sheet Sage / Hooktheory excerpt.

The source metadata and derived timing maps use CC BY-NC-SA 3.0. See
https://github.com/chrisdonahue/sheetsage#hooktheory-dataset for sources.
Put Hooktheory.json.gz and Hooktheory_Raw.json.gz in tests/results as
hook-source.json.gz and world-timing-raw.json.gz respectively.
"""
from collections import Counter
from bisect import bisect_right
import gzip
import hashlib
import json
import math
from pathlib import Path
from statistics import median
import sys
from world_additions import EDITIONS
from joined_sections import PAIRS,UPGRADES,joined
from verified_tempo import REVIEWED

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'tests' / 'results'
MIR_SHA = '917b7cd58f5f4e07d6c36acf7bfad958c99ee05472dab3555399141094698e0c'
RAW_SHA = '716af2979f060400c302ab098dd45d9f8c5fe4d4b3b1fe61c478dd9bdf041634'


def verify(path, expected):
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != expected:
        raise ValueError(f'{path} failed SHA-256 verification: {digest}')


def world():
    data = (ROOT / 'assets/world.js').read_text(encoding='utf-8')
    rows = json.loads(data.split('window.Wind.worldSongs=')[1].rstrip().rstrip(';'))
    return {song['id'].removeprefix('hook-'): song for song in rows}


def records(path, wanted):
    # The expanded raw JSON is several GB. Both official files use the same
    # two-space top-level key indentation. Stream whole entries, retaining only
    # the selected IDs, without ever materialising the full source dictionary.
    with gzip.open(path, 'rb') as stream:
        pending = b''
        while block := stream.read(1 << 20):
            pieces = (pending + block).split(b'\n  "')
            pending = pieces.pop()
            for entry in pieces:
                key, _, raw = entry.partition(b'": ')
                if len(key) == 11 and key.decode('ascii') in wanted:
                    yield key.decode('ascii'), json.loads(raw.rstrip().rstrip(b','))
        key, _, raw = pending.partition(b'": ')
        if len(key) == 11 and key.decode('ascii') in wanted:
            yield key.decode('ascii'), json.JSONDecoder().raw_decode(raw.decode())[0]


def fields(raw):
    d = raw['json']
    return dict(tempos=d['tempos'], meters=d['meters'], end=d['endBeat'] - 1,
                sync=raw['youtube']['sync'], video=raw['youtube']['id'])


def sources(include_archive=False):
    songs = world()
    if include_archive:
        archive=json.loads((DATA/'world-editions.json').read_text(encoding='utf8'))
        assert archive.keys()==EDITIONS.keys() and not archive.keys() & songs.keys()
        songs.update(archive)
    mir, raw = DATA / 'hook-source.json.gz', DATA / 'world-timing-raw.json.gz'
    verify(mir, MIR_SHA)
    verify(raw, RAW_SHA)
    clips = dict(records(mir, songs.keys()|UPGRADES.keys()))
    originals = {k: fields(entry) for k, entry in records(raw, songs)}
    for key in PAIRS:
        clips[key]=joined(key,clips)
        originals[key]['end']=clips[key]['annotations']['melody'][-1]['offset']
    clips={k:clips[k] for k in songs}
    assert clips.keys() == originals.keys() == songs.keys()
    return songs, clips, originals


# For substantial conflicts between clip and score, compare the recording
# and the note values of this specific reduction. A recording BPM on its own
# is insufficient: identical performances can use half- or double-time notation.
REFERENCES = {
    'veoYvlGamdn': (99, 'https://www.beatport.com/track/i-want-it-that-way/20755696'),
    'nLgaXbw_mYp': (72, 'https://songbpm.com/%40the-beatles/let-it-be'),
    'yvmr_bqzgOW': (97, 'https://songbpm.com/%40justin-bieber/boyfriend-pSc4_itBbZ'),
    'AaoGYlAJgeQ': (120, 'https://www.beatport.com/track/come-as-you-are/20909593'),
    'YAg-GPRBole': (133, 'https://songbpm.com/%40wham/freedom'),
    'pyvgPkvLmYq': (114, 'https://www.beatport.com/track/under-pressure/23304133'),
    'kygzOpWrxKB': (117, 'https://songbpm.com/%40madonna/nothing-really-matters'),
    'VMgJzPEAgqK': (109, 'https://www.beatport.com/track/just-the-way-you-are/27347163'),
    'bWgMEDBJglX': (85, 'https://songbpm.com/%40madonna/the-power-of-good-bye'),
    'ROmNnLZEmNw': (113, 'https://songbpm.com/%40radiohead/kid-a'),
}
REFERENCES.update({key:(rate,url) for key,(kind,rate,url,_) in REVIEWED.items()
                   if kind=='reference'})

# Unsynchronised excerpts and analyses which selected an incorrect subdivision.
# Use the annotated source score, including tempo changes within the excerpt.
USE_SCORE=set("""
nJmBOGAEgAV KexEqNvex_B zngRpzbaoJj
AaoGyrlRgeQ nLgaXqOZmYp yvgP_XAjmYq
kygzMnaLmKB ZOxVbOvyxdq nJmBOMBdgAV JNgqMvnJgrz ZwxKMGYVmed
nLgaAkalgYp nJmBjLwXmAV LAgQBkbExyO RPxeOAkzmb_ KexEQnVwx_B
""".split())


def slope(points, at):
    i=min(len(points)-2,max(0,bisect_right(points,(at,float('inf')))-1))
    x,y=points[i]
    u,v=points[i+1]
    return y+(at-x)*(v-y)/(u-x)


def reduction(song,clip):
    # Reproduce build_world.py's grid, leading rest cut and highest-note rule.
    ratio=4/int(song['meter'].split('/')[1])
    notes={}
    for n in clip['annotations']['melody']:
        onset=round(n['onset']*ratio*24)
        stop=round(n['offset']*ratio*24)
        m=n['octave']*12+n['pitch_class']
        if stop>onset and (onset not in notes or notes[onset][1]<m):
            notes[onset]=stop,m
    start=min(notes)/(24*ratio)
    end=notes[max(notes)][0]/(24*ratio)
    return start,end,ratio


def marked(raw,beyond):
    # The raw editor numbers beats from 1. Compound beatUnit=3 denotes a
    # dotted-quarter pulse, i.e. three annotation units per stated beat.
    unit=raw['meters'][0]['beatUnit']
    marks=sorted((t['beat']-1,t['bpm']*unit) for t in raw['tempos'])
    assert marks[0][0]==0
    points=[(0,0)]
    for j,(start,bpm) in enumerate(marks):
        end=marks[j+1][0] if j+1<len(marks) else beyond
        if end>start:
            points.append((end,points[-1][1]+(end-start)*60/bpm))
    return points


def lost_beats(periods,grid,score,clip_rate,raw):
    """Spot a detector skipping a pulse, without flattening genuine rubato.

    A run at least 10% shorter than the local beat is only suspect when the
    whole clip comes out at least half a beat short AND the independent edit,
    the marked tempo and the median observed pulse agree. Do not apply this
    to scores with explicit tempo changes.
    """
    if not clip_rate or len(raw['tempos'])!=1 or len(periods)<3:return False
    expected=60/clip_rate
    typical=median(periods)
    length=(grid[-1][0]-grid[0][0])*expected
    return (abs(score/clip_rate-1)<.025 and abs(typical*score/60-1)<.03 and
            length-(grid[-1][1]-grid[0][1])>=.5*expected and
            min(sum(periods[i:i+3]) for i in range(len(periods)-2))<2.7*typical-1e-8)


def reference_clock(key,song,clip,raw,finish,ratio):
    align=clip.get('alignment') or {}
    refined=align.get('refined')
    cut=align.get('user')
    beyond=max(finish,raw['end'])
    marked_points=marked(raw,beyond)
    score=60*beyond/marked_points[-1][1]
    if key in REFERENCES:
        bpm,_=REFERENCES[key]
        return [(0,0),(beyond,beyond*60*ratio/bpm)],'reference'
    if key in USE_SCORE:
        return marked_points,'score'
    if not cut and raw['sync'].get('abs'):
        cut=dict(beats=[0,raw['end']],times=raw['sync']['abs'])
    def rate(data):
        if data and data['times'][-1]>data['times'][0]:
            return 60*(data['beats'][-1]-data['beats'][0])/(data['times'][-1]-data['times'][0])
        return 0
    pulse,clip_rate=rate(refined),rate(cut)
    reviewed=REVIEWED.get(key)
    if reviewed:
        kind,expected,_,_=reviewed
        assert kind in ('clip','refined')
        measured=clip_rate if kind=='clip' else pulse
        assert abs(measured*ratio/expected-1)<.045,(key,measured*ratio,expected)
        if kind=='clip':
            return [(x,y*score/clip_rate) for x,y in marked_points],'clip'
    # Refine only when the alignment covers the notated segment and agrees
    # with the authored pulse or the independently marked recording duration.
    if refined and (reviewed or abs(pulse/score-1)<=.13 or
                    (.58<=pulse/score<=1.55 and abs(clip_rate/pulse-1)<.045)):
        times=refined['times']
        grid=list(zip(refined['beats'],[t-times[0] for t in times]))
        periods=[(v-y)/(u-x) for (x,y),(u,v) in zip(grid,grid[1:])]
        if lost_beats(periods,grid,score,clip_rate,raw):
            # Keep the written pulse when it agrees within half a percent.
            # Otherwise preserve the intended clip length to sub-beat precision.
            if abs(clip_rate/score-1)<.005:return marked_points,'score'
            return [(x,y*score/clip_rate) for x,y in marked_points],'clip'
        if min(periods)>.1 and max(periods)/min(periods)<2:
            # Keep actual downbeats. For an untracked tail, extend by the
            # local median rather than the final detector fluctuation.
            if beyond>grid[-1][0]:
                x,y=grid[-1]
                grid.append((beyond,y+(beyond-x)*median(periods[-4:])))
            return grid,'refined'
    trustworthy=raw['sync'].get('abs') is not None
    permitted=.12 if trustworthy else .045
    if (cut and clip_rate*ratio<=240 and
        (abs(clip_rate/score-1)<=permitted or
         (trustworthy and .58<clip_rate/score<1.30 and
          (score==128 or key in {'wDpgvANDmad','d_gwywNQoGV','eWxLEnMMoaK','yvmrBaEzmOW','Wegldd_vgrY','QLgnaOdZm-V'})))):
        # Preserve relative ritardandi when only the start and end are known.
        return [(x,y*score/clip_rate) for x,y in marked_points],'clip'
    return marked_points,'score'


def swing_points(points,raw):
    # Apply only the explicitly notated swing. Offbeats move inside the
    # surrounding pair. Both ends of every pair keep their original time.
    out=dict(points)
    count=0
    for i,t in enumerate(raw['tempos']):
        fraction=t.get('swingFactor') or .5
        if abs(fraction-.5)<1e-9:continue
        assert .5<fraction<.8
        step=t['swingBeat']
        pos=t['beat']-1
        end=raw['tempos'][i+1]['beat']-1 if i+1<len(raw['tempos']) else raw['end']
        while pos+2*step<=end+1e-7:
            a,b=slope(points,pos),slope(points,pos+step*2)
            out[pos]=a
            out[pos+step]=a+fraction*(b-a)
            out[pos+2*step]=b
            count+=1
            pos+=2*step
    return sorted(out.items()),count


def compact(x):
    n=round(float(x),9)
    return int(n) if n.is_integer() else n


def build(key,song,clip,raw):
    start,end,ratio=reduction(song,clip)
    points,source=reference_clock(key,song,clip,raw,end,ratio)
    grid,swing=swing_points(points,raw)
    origin=slope(grid,start)
    result=[[0,0]]
    for x,t in grid:
        if start+1e-8<x<end-1e-8:
            result.append([compact((x-start)*ratio),compact(t-origin)])
    result.append([compact((end-start)*ratio),compact(slope(grid,end)-origin)])
    assert all(a<x and b<y for (a,b),(x,y) in zip(result,result[1:])),key
    beats,seconds=result[-1]
    bpm=max(30,min(240,math.floor(60*beats/seconds+.5)))
    stats=dict(name=song['name'],author=song['author'],source=source,old=song['bpm'],
               bpm=bpm,beats=beats,seconds=seconds,start=start,stop=end,segments=len(result)-1,
               score=raw['tempos'][0]['bpm'],swing=swing)
    if key in REFERENCES:stats['url']=REFERENCES[key][1]
    if key in REVIEWED:
        assert source==REVIEWED[key][0],(key,source)
        stats['url']=REVIEWED[key][2]
    return [bpm,source,result],stats


def main():
    sys.stdout.reconfigure(encoding='utf8')
    songs,clips,originals=sources(include_archive=True)
    retired={}
    for key,(target,scale,start) in EDITIONS.items():
        old=songs.pop(key)
        timing,_=build(key,old,clips[key],originals[key])
        retired[old['id']]={k:old[k] for k in ('id','name','author','root','meter','src','pickup','changes','source')}
        retired[old['id']].update(bpm=timing[0],timing=timing,target='hook-'+target,scale=scale,start=start)
    (ROOT/'assets/editions.js').write_text('/* Old practice references only. Sheet Sage / Hooktheory, CC BY-NC-SA 3.0. */\nwindow.Wind.olderEditions='+
        json.dumps(retired,ensure_ascii=False,separators=(',',':'))+';\n',encoding='utf8',newline='\n')
    assert not USE_SCORE.intersection(REFERENCES.keys()|REVIEWED.keys())
    reviewed_ids=USE_SCORE|REFERENCES.keys()|REVIEWED.keys()
    assert reviewed_ids<=songs.keys(),reviewed_ids-songs.keys()
    timing,report={},{}
    for key,s in songs.items():
        record,row=build(key,s,clips[key],originals[key])
        timing[s['id']]=record
        report[s['id']]=row
    assert len(timing)==len(songs)==1488
    summary=dict(total=len(timing),sources=Counter(e[1] for e in timing.values()),
                 maps=sum(len(e[2])>2 for e in timing.values()),swing=sum(e['swing']>0 for e in report.values()),
                 slower=sum(e['bpm']<e['old'] for e in report.values()),faster=sum(e['bpm']>e['old'] for e in report.values()))
    dest=ROOT/'assets/world-timing.js'
    dest.write_text('/* Sheet Sage / Hooktheory, CC BY-NC-SA 3.0. See SOURCES.md. */\nwindow.Wind.worldTiming='+
                    json.dumps(timing,separators=(',',':'))+';\n',encoding='utf8',newline='\n')
    notes={'hook-'+k:[url,REVIEWED[k][3] if k in REVIEWED else ''] for k,(_,url) in REFERENCES.items()}
    notes.update({'hook-'+k:[url,note] for k,(_,_,url,note) in REVIEWED.items()})
    assert all(url.startswith('https://') for url,_ in notes.values())
    (ROOT/'assets/tempo-notes.js').write_text('window.Wind.tempoNotes='+
        json.dumps(notes,ensure_ascii=False,separators=(',',':'))+';\n',encoding='utf8',newline='\n')
    (DATA/'world-timing.json').write_text(json.dumps(dict(summary=summary,details=report),indent=2,ensure_ascii=False),encoding='utf8')
    print(summary,dest.stat().st_size)


if __name__=='__main__':
    main()
