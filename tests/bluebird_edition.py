"""Staff transcription, A major. Source tenholes.com edition, personal practice only.
Bars start with the downbeat after a three-eighth pickup. Cells have one
beat each; {abc} means three equal quarters in two beats. Dashes are ties.
"""
from fractions import Fraction
from urllib.parse import quote
from song_build import json,tmp

def add_bluebird(make,linear):
    bars=[]
    def bar(chord,phrase):
        bars.append((chord,phrase))
    def pickup():
        bar('F#m,C#7','0 0 03 67')
    def hook(opening=False):
        bar('D,C#m','A - 7 -6')
        bar('F#m','- - 03 67')
        bar('Bm,E','A A B AB')
        bar('A','-C - 03 67')
        bar('D,C#7','A - 7 -6')
        bar('F#m' if opening else 'Bm,E','- - 06 CB')
        bar('Bm,E','06 CB 05 -5')
    def tail(more):
        for _ in range(more):
            bar('F#m','-6 - 06 CB')
            bar('Bm,E','06 CB 05 -5')
    def figure(kind):
        bar('D,E','-C CC B -B')
        bar('C#m,F#m',('-A 7A - 0A' if kind=='first' else '-C 7A - 0A'))
        bar('D,Bm','-7 56 -5 36')
    def verse():
        bar('F#m,E','A3 A7 -6 56')
        bar('D,C#m','-1 23 -3 33')
        bar('Bm,E','45 65 -5 55')
        bar('D,C#7','67 A7 03 67')
        bar('F#m,E','A3 A7 -6 56')
        bar('D,C#m','-1 23 -3 33')
        bar('Bm,E','4 A 76 55')
        bar('F#m','-6 - 03 67')
        bar('D','A 0A - A')
        bar('E','7A -7 -7 7A')
        bar('C#m','B 0B - B')
        bar('F#m','{A76} 06 AB')
        bar('Bm','C 6A -B -C')
        bar('Bm','- 0C E DC')
        bar('C#7','- - - -')
        bar('C#7','- - 03 67')
    pickup()
    hook(True)
    bar('F#m,C#7','-6 - - 0C')
    figure('first')
    bar('C#sus,C#7','- -7 - 0C')
    figure('second')
    bar('C#sus,C#7','- -7 03 67')
    assert len(bars)==17
    verse()
    for section in (1,2,3):
        assert len(bars)=={1:33,2:73,3:106}[section]
        hook()
        bar('F#m,C#7','-6 - 03 67')
        hook()
        if section==1:
            tail(2)
            bar('F#m,C#7','-6 - - 0C')
            figure('second')
            bar('C#sus,C#7','- -7 03 67')
            verse()
        elif section==2:
            bar('F#m','-6 - - -')
            # Retain all eight bars of the guitar break. No lead doubling.
            for ch in ['D','C#m','Bm','F#m','D','C#m','Bm','C#7']:
                bar(ch,'0 0 0 0' if ch!='C#7' else '0 0 0 06')
            for ch,next_beat in [('D','06'),('C#m','0067')]:
                bar(ch,'C 66 -5 -6')
                bar(ch,'- - - '+next_beat)
            bar('Bm','{A6A} - 007A')
            bar('C#m','{B7B} - 00AB')
            bar('D','{CCC} {BAB}')
            bar('C#7','C - - -')
            bar('C#7','- - 03 67')
        else:
            tail(2)
            bar('F#m,C#7','-6 - - 0C')
            figure('second')
            bar('C#sus','- -7 - -')
            bar('C#7','7 - - -')
            bar('F#m','A - - -')
    assert len(bars)==132
    chords={'D':(2,4),'C#m':(1,3),'C#7':(1,4,10),'F#m':(6,3),'Bm':(11,3),'E':(4,4),'A':(9,4),'C#sus':(1,5)}
    notes=[];changes=[];x=Fraction(0);hold=False
    for i,(ch,phrase) in enumerate(bars):
        parts=ch.split(',')
        for j,tag in enumerate(parts):
            r,t,*more=chords[tag]
            changes.append((4*i+4*j/len(parts),r,r,[(r+k)%12 for k in [0,t,7,*more]]))
        for word in phrase.split():
            triple=word.startswith('{')
            token=word.strip('{}')
            unit=Fraction(2 if triple else 1,len(token))
            for c in token:
                if c=='-':
                    assert hold and notes[-1][1]==float(x),(i,word)
                    notes[-1][1]=float(x+unit)
                elif c=='0':
                    hold=False
                else:
                    m=69+[0,2,4,5,7,9,11,12,14,16,17,19]['1234567ABCDE'.index(c)]
                    notes.append([float(x),float(x+unit),m])
                    hold=True
                x+=unit
        assert x==4*(i+1),(i,phrase,x)
    # Independent first-line timestamps of the 218 s single. No lyric text.
    import re
    row=json.loads((tmp/'sync-89.json').read_text('utf8'))[1]
    times=[int(m[1])*60+float(m[2]) for m in re.finditer(r'\[(\d+):([\d.]+)\]\s*[^\s\[]',row['syncedLyrics'])]
    entrances=[0,16,24,32,40,56,64,72,80,105,113]
    seconds=[times[j]-times[0]for j in [0,2,6,8,10,14,18,20,22,26,28]]
    assert max(abs(bar*240/152-t)for bar,t in zip(entrances,seconds))<.55
    path='harmonica/329-《青鸟--from 火影忍者》.png'
    url='https://github.com/xks19943/notation/blob/a91b5309ee88cca57bf165c171532df02b5d3d97/'+quote(path)
    make('bluebird','ブルーバード','生物股长','日语',notes,linear(152),'reference',
        '蓝调口琴网《青鸟》五线谱，按反复记号、两种结尾及谱面和弦整理。参照单曲版分句时间，保留八小节器乐间奏与结尾。仅供非商业个人练习。',url,
        aliases='青鸟 青鳥 火影忍者 Naruto 疾风传 Blue Bird Ikimonogakari いきものがかり 生物股長 qingniao qn',grid=12,harmonies=changes,notation_root=69)
