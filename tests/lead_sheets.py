"""Transcriptions from vocal lead sheets, expanded by the actual recorded form.
One space is one quarter. A–G are upper-octave degrees 1–7, '-' carries
the previous pitch, 0 denotes silence. No lyrics/images in the distributed data.
"""
from song_build import *
from urllib.parse import quote
def melody(line,root):
    at=0;ns=[];carry=False
    for part in line.split('|'):
        beats=part.split()
        if not beats:continue
        assert len(beats)==4,beats
        for units in beats:
            assert len(units) in [1,2,4],units
            length=1/len(units)
            for c in units:
                if c=='-':
                    assert carry,(part,at)
                    ns[-1][1]=at+length
                elif c=='0':carry=False
                else:
                    k='1234567ABCDEFG'.index(c)
                    pitch=root+12*(k//7)+[0,2,4,5,7,9,11][k%7]
                    ns.append([at,at+length,pitch]);carry=True
                at+=length
    return ns
def harmony(text,root):
    seq=[]
    for k,bar in enumerate(text.split()):
        parts=bar.split('.')
        for i,token in enumerate(parts):
            code,_,low=token.partition('/')
            def degree(q):return (root+[0,2,4,5,7,9,11][int(q[0])-1]+q.count('#'))%12
            pc=degree(code)
            triad=[0,5 if 's' in code else 3 if 'm' in code else 4,7]
            if code.endswith('7'):triad.append(11 if 'M' in code else 10)
            seq.append((4*k+4*i/len(parts),pc,degree(low)if low else pc,[(pc+v)%12 for v in triad]))
    return seq

def north():
    # Opening pickup 1.5 quarters into bar 1. The second verse is 116 quarters
    # later. Its ending and the last refrain have different pickups.
    verse="""0 04 43 21 | 23 - - 0 | 0 04 43 21 | 21 - 01 35 |
    5 1 65 53 | 5 1 65 53 | 32 - 65 53 | 3 2 - 0 |
    0 04 43 21 | 23 - - 0 | 0 04 43 21 | 2 1 01 37 |
    7A -A AB A7 | 7A -A AB AB | CB -A AB AB | CD CB 25 5B |"""
    chorus="""BA-A -C CB 76 | 6-55 - 05 5A | A4 -A A7 AB | B-CC - 05 5B |
    BA-A -C CB 76 | 65 5-3B -BA- 05 | 5-6A ---A 43 B-AA |"""
    last="""BA-A -C CB 7-66 | --55 - 05 5A | A4 -A A7 AB | B-CC - 06 5C |
    BA-A -C BA 76 | 65 5-3B -BA- 05 | 5-6A ---A 43 B-AA | - - - 05 |
    5-6A ---A 43 2 | - - - 1 | - -0 0 0"""
    rest=' 0 0 0 0 |'*5
    notes=melody(verse+chorus+' - - - 0 |'+rest+verse.replace('0 04 43 21 | 2 1','0 04 43 23 | 2 1')+chorus+' - - 05 5B |'+last,65)
    vc='2m7 6m 2m7 6m 4M7 3m7.6m7 2m7 57 2m7 6m 2m7 6m 4M7 3m7.6m7 2m7 5s7.57 '
    cc='4.5/4 3m7.6m7 2m7.37 6m7.5m7 4.5/4 3m7.6m7 2m7.57 1 '
    hc=harmony(vc+cc+'1 4 6m 4 4 '+vc+cc+cc+'2m7.5s7 57.1 1',65)
    assert notes[-1][0]==251
    return notes,hc
def confession():
    verse="""0AA7 A-07 A-7A 00BC | 0776 7-06 7-67 0A | 0 6A CB AC | - - 0C C-BA |
    0AA7 A-07 A-7A 00BC | 0776 7-06 7-67 0A | 0 6A CB AA | - - - 67 |
    AA AA 6 67 | AA AB B 56 | 77 77 5 56 | 77 7A A--A AB |
    CC C6 A AB | CC C-CB A AB | CC CC -A CB | - - 05 DC |"""
    refrain="""- DC -B -B | A BC -A - | 6 AE -A CC | - - 05 DC |
    - DC -B -B | A BC -E - | E 7A -B -A |"""
    # The bridge is instrumental; leave this space for the rhythm section.
    rest=' 0 0 0 0 |'*8
    # Slower closing phrase with the last entrance delayed by about three beats.
    ending="""- DC -B -B | A BC -A - | - - 06 -A | -E --A- ---C - |
    - - 0 0"""
    # Build the two verses and the different recorded endings.
    notes=melody(verse+refrain+' - - - 0 |'+rest+verse+refrain+' - - 05 DC |'+refrain+' - - 05 DC |'+ending,59)
    return notes

def close_editions(make,linear,delta_data):
    for tag,title,slug,alias,bpm,ns,hc in [
        ('jay-yiluxiangbei','一路向北','yiluxiangbei','头文字D Initial D',67,*north()),
        ('jay-gaobai','告白气球','gaobaiqiqiu','Love Confession',90,confession(),None)]:
        src='周杰伦 · 方文山。依据公开简谱按原唱段落展开，含间奏与不同的尾段。'
        if hc:src+=' 蔡科俊编曲，按谱面和弦配奏。'
        url='https://github.com/Flame-shi/musical-notation/tree/d270cf5f912225d8e9ac016e8a7a2a0299204f56/'+quote('周杰伦')
        make(slug,title,'周杰伦','华语',ns,linear(bpm),'reference',src,url,aliases=alias,grid=8,timingid=tag,harmonies=hc,edition='主旋律全谱')
    paths=json.loads((tmp/'delta-index.json').read_text('utf8'))
    for sid,slug,title,artist,bpm,why in [
        (5,'qilixiang','七里香','周杰伦',71,'谱稿时值已还原到四分音符网格。按原唱半拍速 71 BPM，核对了两段副歌与中间的间奏。'),
        (52,'qinghuaci','青花瓷','周杰伦',108,'按原唱 108 BPM，保留完整第二段和尾段升调。'),
        (46,'qifengle','起风了','买辣椒也用券',75,'按原唱的两次主歌间隔 92.8 秒核对 116 拍，并按录音位置留出两处间奏。')]:
        d,raw=delta_data(sid)
        if sid==5:
            # The source writes two eighths per 1.785714 quarter notes. The
            # printed vocal pickup is half a beat before bar 1.
            notes=[(round(x*.56*4)/4,round(y*.56*4)/4,m)for x,y,m in raw]
            assert max(abs(x*.56-a)for (x,y,m),(a,b,p) in zip(raw,notes))<.005
            phase=3.5
        elif sid==46:
            # Remove the instrumental line from the solo. The 4-bar written
            # link is 3 bars in this recording. An 8-bar instrumental break
            # precedes the final two choruses. Keep the band running throughout.
            notes=[]
            for x,y,m in raw:
                if 104<=x<120 or x>=288:continue
                add=0 if x<104 else -4 if x<215 else 28
                notes.append((x+add,y+add,m))
            phase=0
            assert sum(a==116 for a,b,m in notes)==1
            assert sum(a==243 for a,b,m in notes)==1
        else:notes=raw;phase=0
        source='Harmonica Deck 社区 · '+d['sharedBy']+' 的旋律改编。'+why
        url='https://github.com/JikoSchnee/delta-harmonica-macro/blob/4ee62070cc4fb7b7ca8ae03b3a156e5e1b67bb04/'+quote(paths[sid])
        make(slug,title,artist,'华语',notes,linear(bpm),'reference',source,url,phase=phase,
             aliases={'qilixiang':'Qi Li Xiang','qinghuaci':'青花瓷 青花磁','qifengle':'The Wind Rises'}[slug],edition='全曲改编')
