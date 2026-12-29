"""Correct the abstract four-units-per-bar grid without moving any attacks.

Use the project's explicit meter annotations, never guess from a fast bar.
Each old clock knot already lands on the recorded downbeat. Change its
written beat coordinate, keeping every recorded second intact.
"""
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT/'tests/results'
ASSETS = ROOT/'assets'
SOURCES = {'song-hey-jude':'hey_jude_dt',
           'song-the-sounds-of-silence':'the_sounds_of_silence_tdc'}

def fix(song, timing, audit):
    sid = song['id']
    if sid not in SOURCES or song.get('meterRevision'):
        return
    with zipfile.ZipFile(RESULTS/'rock-e.zip') as z:
        labels = z.read('rs200_harmony_exp/'+SOURCES[sid]+'.txt').decode()
    # The time file uses zero-based bar IDs. The lead part starts at its
    # first onset, so the monitor's displayed numbers may differ.
    marks = [(labels[:m.start()].count('|')*4-audit['first'], m[1])
             for m in re.finditer(r'\[(\d+/\d+)\]',labels)]
    starts = [a for a,m in marks if m=='2/4']
    assert marks == [mark for a in starts for mark in [(a,'2/4'),(a+4,'4/4')]]
    assert song['meter']=='4/4' and song['pickup'] and starts
    points = timing[2]
    bars = song['src'].split('|')
    assert len(bars)==len(points)-1
    # The selected local scores use only these durations in the short bars.
    halve = {':2':'', '':'/', '.':'/.', '//':'///', '/':'//'}
    for a,signature in marks:
        k = next(i for i,p in enumerate(points) if p[0]==a)
        assert points[k+1][0]-a==4
        tokens = bars[k].split()
        if signature=='2/4':
            for j,token in enumerate(tokens):
                head,dur,tie = re.fullmatch(r"([#b]?[0-7][,']*)([^~]*)(~?)",token).groups()
                tokens[j]=head+halve[dur]+tie
        bars[k]=' ['+signature+'] '+' '.join(tokens)+' '
    song['src']='|'.join(bars)
    def convert(x):
        return round(x-sum(max(0,min(4,x-a))*.5 for a in starts),8)
    for p in points:
        p[0]=convert(p[0])
    for c in song['changes']:
        a,d=c[:2]
        c[:2]=convert(a),round(convert(a+d)-convert(a),6)
    end=points[-1][0]
    assert end==convert(audit['beatEnd'])
    song['meterRevision']={'oldStarts':starts, 'bpm':timing[0]}
    song['bpm']=timing[0]=round(end*60/points[-1][1])
    song['source']+=' 保留 '+str(len(starts))+' 处 2/4 变拍。'
    audit.update(beatEnd=end,bpm=song['bpm'],source=song['source'],shortBars=len(starts))

if __name__=='__main__':
    def dump(data):
        return json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    def load(name):
        return (ASSETS/name).read_text('utf8').splitlines(keepends=True)
    def read(rows,key):
        prefix='window.Wind.'+key+'='
        i=next(i for i,r in enumerate(rows) if r.startswith(prefix))
        return i,prefix,json.loads(rows[i][len(prefix):].strip()[:-1])
    scores=load('world.js')
    clocks=load('world-timing.js')
    i,ps,songs=read(scores,'worldSongs')
    j,pt,timings=read(clocks,'worldTiming')
    path=RESULTS/'world-audit.json'
    audit=json.loads(path.read_text('utf8'))
    for s in songs:
        fix(s,timings[s['id']],audit[s['id']])
    scores[i]=ps+dump(songs)+';\n'
    clocks[j]=pt+dump(timings)+';\n'
    for target,content in [(ASSETS/'world.js',''.join(scores)),
                           (ASSETS/'world-timing.js',''.join(clocks)),(path,dump(audit))]:
        if content!=target.read_text('utf8'):
            target.write_text(content,'utf8',newline='\n')
