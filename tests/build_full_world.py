"""Build complete lead lines from pinned sources. Never expand a short extract as a verse."""
from song_build import *
import csv, subprocess, unicodedata, urllib.parse
from vocal_lines import adapt,locate
from build_pop_timing import Tempo
from pypinyin import lazy_pinyin

# The ids are for bookmarked practice editions. Keep titles and vocalists distinct.
bb_pick={
 '1983_1':'every-breath', '1988_4':'never-gonna-give-you-up',
 '1996_3':'because-you-loved-me','1998_4':'truly-madly-deeply','2004_4':'this-love',
 '2006_4':'youre-beautiful','2008_5':'apologize','2009_5':'love-story',
 '2010_3':'hey-soul-sister',
 '2011_1':'rolling-in-the-deep','2011_3':'firework','2012_2':'call-me-maybe',
 '2012_4':'payphone','2014_3':'all-of-me','2014_5':'counting-stars',
 '2015_2':'thinking-out-loud','2015_3':'see-you-again','2015_5':'sugar',
 '2016_1':'love-yourself','2017_1':'shape-of-you','2017_5':'something-just-like-this',
 '2018_2':'perfect','2022_4':'easy-on-me','2023_2':'flowers'}
bb_extra={
 '1962_2':'cant-stop-loving-you',
 '1964_1':'hold-your-hand',
 '1964_2':'she-loves-you',
 '1964_3':'hello-dolly',
 '1965_5':'lovin-feelin',
 '1970_1':'bridge-over-troubled-water',
 '1970_2':'close-to-you',
 '1971_5':'mend-a-broken-heart',
 '1973_3':'killing-me-softly',
 '1978_4':'stayin-alive',
 '1981_2':'endless-love',
 '1983_2':'billie-jean',
 '1983_5':'beat-it',
 '1984_5':'against-all-odds',
 '1985_1':'careless-whisper',
 '1985_4':'know-what-love-is',
 '1986_2':'say-you-say-me',
 '1990_2':'must-have-been-love',
 '1991_1':'everything-i-do',
 '1993_1':'always-love-you',
 '1994_4':'power-of-love',
 '1997_1b':'candle-in-the-wind',
 '1999_5':'baby-one-more-time',
 '2001_2':'fallin',
 '2004_3':'if-i-aint-got-you',
 '2007_2':'umbrella',
 '2008_3':'no-one',
 '2009_2':'poker-face',
 '2015_1':'uptown-funk',
}
bb_pick.update(bb_extra)
# Persist the gate's exclusions so a direct rebuild cannot reintroduce them.
rejected=set((root/'tests/wave-c-rejected.txt').read_text('utf8').split())
# The chart records the performer of this edition. Credit earlier recordings
# separately, without binding a cover to the original artist's shelf.
originals={
 'cant-stop-loving-you':'Don Gibson', 'close-to-you':'Richard Chamberlain',
 'killing-me-softly':'Lori Lieberman', 'always-love-you':'Dolly Parton',
 'power-of-love':'Jennifer Rush'}
lm_extra={
 33:('annies-song','安妮之歌'),75:('blowing-in-the-wind','答案在风中飘 Blowin’ in the Wind'),
 102:('cant-help-falling-in-love','情不自禁爱上你 猫王'),139:('dancing-queen','舞后'),
 217:('fields-of-gold','金色麦田'),621:('shape-of-my-heart','这个杀手不太冷 Léon')}
rock_pick={
 'let_it_be_dt':('Let It Be','The Beatles','顺其自然 让它去'),
 'hey_jude_dt':('Hey Jude','The Beatles','嘿朱迪'),
 'yesterday_tdc':('Yesterday','The Beatles','昨日'),
 'imagine_tdc':('Imagine','John Lennon','想象 约翰列侬'),
 'the_sounds_of_silence_tdc':('The Sound of Silence','Simon & Garfunkel','寂静之声 沉默之声 The Sounds of Silence'),
 'california_dreamin_tdc':("California Dreamin’",'The Mamas & the Papas','加州梦 重庆森林'),
 'hotel_california_dt':('Hotel California','Eagles','加州旅馆 老鹰乐队')}
lakh_pick={
 0:(6,'that-way','I Want It That Way','Backstreet Boys','后街男孩'),
 15:(1,'my-heart','My Heart Will Go On','Céline Dion','我心永恒 泰坦尼克号 Titanic'),
 20:(4,'lemon-tree','Lemon Tree','Fools Garden','柠檬树 Fool’s Garden'),
 23:(9,'country-roads','Take Me Home, Country Roads','John Denver','乡村路带我回家 约翰丹佛'),
 29:(6,'fool-again','Fool Again','Westlife','西城男孩')}
delta_pick={
 2:('lemon','Lemon','米津玄师','米津玄師 八爷 Yonezu Kenshi Kenshi Yonezu 非自然死亡 石原里美'),
 4:('one-more-time','One more time, One more chance','山崎将义','山崎まさよし 山崎将義 秒速五厘米 Masayoshi Yamazaki'),
 8:('zenzenzense','前前前世','RADWIMPS','你的名字 君の名は Zenzenzense 前前前世'),
 13:('senbonzakura','千本桜','初音未来','千本樱 黒うさP 初音ミク Hatsune Miku Senbonzakura'),
 18:('dango','だんご大家族','茶太','团子大家族 Clannad dango daikazoku Chata'),
 30:('gokuraku','極楽浄土','GARNiDELiA','极乐净土 Gokuraku Jodo 美依礼芽'),
 39:('gunjo','群青','YOASOBI','群青 ぐんじょう Gunjo Gunjou 夜游'),
 50:('yuki-no-hana','雪の華','中岛美嘉','雪之华 雪之花 中島美嘉 Mika Nakashima Yuki no Hana')}
artist_tags={
 'The Beatles':'披头士 甲壳虫 乐队','Michael Jackson':'迈克尔杰克逊 MJ','Taylor Swift':'泰勒斯威夫特 霉霉',
 'Ed Sheeran':'艾德希兰 黄老板','Adele':'阿黛尔 阿黛儿','Céline Dion':'席琳迪翁 席琳狄翁 Celine Dion',
 'Westlife':'西城男孩','Maroon 5':'魔力红 Maroon5','John Legend':'约翰传奇','James Blunt':'詹姆斯布朗特',
 'The Weeknd':'盆栽哥 威肯','Katy Perry':'水果姐 凯蒂佩里','Whitney Houston':'惠特尼休斯顿',
 'OneRepublic':'共和时代 共和世代','Mariah Carey':'玛丽亚凯莉 花蝴蝶','Justin Bieber':'贾斯汀比伯',
 'The Chainsmokers & Coldplay':'烟鬼组合 酷玩乐队','Daniel Powter':'丹尼尔波特','John Denver':'约翰丹佛',
 'Backstreet Boys':'后街男孩','Eagles':'老鹰乐队','John Lennon':'约翰列侬','Fools Garden':'愚人花园',
 '中岛美嘉':'中島美嘉 Mika Nakashima','山崎将义':'山崎まさよし 山崎将義 Masayoshi Yamazaki',
 '生物股长':'生物股長 Ikimonogakari いきものがかり',
 '米津玄师':'米津玄師 Kenshi Yonezu Yonezu Kenshi 八爷','初音未来':'初音ミク Hatsune Miku 黒うさP'}
bb_tags={'see-you-again':'速度与激情 再见','love-story':'爱情故事','careless-whisper':'无心快语',
         'counting-stars':'数星星','bad-day':'糟糕的一天','hero':'英雄','perfect':'完美',
         'rolling-in-the-deep':'坠入深渊','shape-of-you':'你的样子','always-love-you':'保镖 我会永远爱你'}
bb_tags.update({
 'bridge-over-troubled-water':'恶水上的大桥 忧愁河上的金桥',
 'close-to-you':'靠近你 遥远的她','endless-love':'无尽的爱',
 'everything-i-do':'侠盗罗宾汉','power-of-love':'爱的力量','candle-in-the-wind':'风中之烛',
 'against-all-odds':'似水流年','stayin-alive':'周末夜狂热','say-you-say-me':'白夜',
 'hold-your-hand':'我想握住你的手','billie-jean':'比莉珍','beat-it':'避开',
 'must-have-been-love':'风月俏佳人','baby-one-more-time':'爱的初告白'})
def key(s):
    return re.sub(r'[^\w]','',unicodedata.normalize('NFKD',s).lower()).replace('_','')
def pinyin(s):
    words=lazy_pinyin(''.join(re.findall('[一-鿿]',s)))
    return ''.join(words)+' '+''.join(t[0] for t in words)

def clock(knots,start,end):
    a=bounds(knots,start)
    return [[0.,0.]]+[[b-start,t-a]for b,t in knots if b>start+1e-6 and b<end-1e-6]+[[end-start,bounds(knots,end)-a]]
def linear(bpm):return [[0.,0.],[10000.,600000./bpm]]

def delta_data(i):
    d=json.loads((tmp/f'delta-{i}.txt').read_text('utf8'))
    x=0;notes=[]
    for t in d['jianpu'].split():
        if t=='|':continue
        f=re.fullmatch(r"([b#,']*)([0-7])([b#,']*)(?:([_]*)(\.*)(-*)|:([.\d]+))",t)
        if not f:raise ValueError((i,t))
        marks=f[1]+f[3];n=int(f[2])
        l=float(f[7]) if f[7] else 2**(-len(f[4]))*(2-2**-len(f[5]))+len(f[6])
        m=60+12*(marks.count("'")-marks.count(','))+marks.count('#')-marks.count('b')+[0,2,4,5,7,9,11][n-1]
        if n:notes.append((x,x+l,m))
        x+=l
    return d,notes

def harmonic(keyname,kt,kt_inv):
    data=zipfile.ZipFile(tmp/'rock-h.zip').read(f'rs200_harmony_clt/{keyname}.clt').decode()
    rows=[]
    for line in data.strip().splitlines():
        f=line.split()
        if len(f)<7:continue
        at=round(bounds(kt_inv,float(f[0]))*24)/24
        chord=f[2].split('/')[0]
        root=int(f[6])
        roman=re.sub('[^ivIV]','',chord)
        third=5 if 's4' in chord else 3 if roman.islower() else 4
        bass=7 if '64'in chord else third if '6'in chord else 0
        tones=[root,(root+third)%12,(root+7)%12]
        if '7'in chord or '65'in chord or '9'in chord:tones.append((root+(11 if chord=='IV7' else 10))%12)
        if '9'in chord:tones.append((root+2)%12)
        rows.append((at,root,(root+bass)%12,tones))
    return rows

def measure_length(meter):
    n,d=map(int,meter.split('/'))
    return n*4/d
def standardized(data,knots,grid):
    clean=[]
    for a,b,m,*v in sorted(data):
        x=round(a*grid);y=max(x+1,round(b*grid))
        if clean and x==clean[-1][0]:
            if m<=clean[-1][2]:continue
            clean.pop()
        if clean:
            prev=clean[-1]
            gap=bounds(knots,x/grid)-bounds(knots,prev[1]/grid)
            if gap<=.102 or x-prev[1]<=grid/8:prev[1]=x
        clean.append([x,y,m,a])
    return clean

def make(slug,name,artist,lang,notes,knots,kind,source,url,meter='4/4',aliases='',grid=8,
         harmonies=None,timingid='',phase=0,edition='主旋律全谱',notation_root=None,readable=False,piano_bridge=None):
    uid='song-'+slug
    ns=standardized(notes,knots,grid)
    mvs=[n[2] for n in ns]
    shift=fit(mvs)
    root=notation_root+shift if notation_root is not None else root_for([m+shift for m in mvs])
    zero=ns[0][0]
    bar=measure_length(meter)
    line=clock(knots,zero/grid,ns[-1][1]/grid)
    time0=bounds(knots,zero/grid)
    original=[(a-zero,b-zero,m+shift) for a,b,m,t in ns]
    actual=[bounds(knots,t)-time0 for a,b,m,t in ns]
    start=zero+round(phase*grid)
    changed,perf,stats=adapt(original,line,grid,timingid or uid,root,bar,start,actual)
    if readable:
        from readable_vocals import engrave
        changed,perf=engrave(changed,perf,line,grid,bar,start)
    new_end=changed[-1][1]/grid
    if new_end>line[-1][0]+1e-6:line.append([new_end,bounds(line,new_end)])
    src,glyphs=score(changed,root,bar,grid,phase=start)
    assert sum(glyphs)==changed[-1][1] and len(glyphs)<5000
    length=line[-1][1];bpm=round(new_end*60/length)
    if not (20<=bpm<=240 and length>90 and len(changed)>100):
        if slug in bb_extra.values() or slug in {v[0] for v in lm_extra.values()}:
            print('SKIP',uid,length,bpm,len(changed))
            return
        raise ValueError((uid,length,bpm,len(changed)))
    tags=artist_tags.get(artist,'')
    artist_words=' '.join([tags,pinyin(artist)]).strip()
    other=pinyin(name)
    if stats.get('notes',0):source+=' 已参考逐字时间微调吹奏时值。'
    if shift%12:source+=' 为适配口琴音域，整体移调 '+str(shift)+' 个半音。'
    s={'id':uid,'name':name,'author':artist,'lang':lang,'root':root,'bpm':bpm,'meter':meter,
       'src':src,'art':['lake','sun','flower','moon','road','sky'][len(songs)%6],'source':source,
       'artistTags':artist_words,'aliases':' '.join([aliases,tags,pinyin(artist),other,{'日语':'日文 日本 JPOP','英语':'英文 欧美','华语':'中文'}[lang]]).strip(),
       'pickup':bool(start%round(bar*grid)),'edition':edition,'category':'影视' if slug in film else '流行'}
    if piano_bridge:
        s['pianoBridge']=[[a-zero/grid,b-a,m+shift]for a,b,m in piano_bridge]
        assert all(0<=x<x+d<=new_end and 21<=m<=108 for x,d,m in s['pianoBridge'])
    if harmonies:
        rows=[]
        for k,(x,r,b,tones) in enumerate(harmonies):
            a=max(0,x-zero/grid);z=min(new_end,harmonies[k+1][0]-zero/grid if k+1<len(harmonies) else new_end)
            if z<=a:continue
            rows.append([round(a,6),round(z-a,6),(r+shift)%12,(b+shift)%12,[(t+shift)%12 for t in tones]])
        if rows:s['changes']=rows
    songs.append(s)
    timings[uid]=[int(bpm),kind,roundline(line)]
    links[uid]=[url]
    if perf:phrasing[uid]=perf
    meta[uid]=dict(title=name,author=artist,source=source,seconds=round(length,3),raw=len(notes),attacks=len(changed),
                   bpm=bpm,kind=kind,grid=grid,move=shift,first=round(zero/grid,6),beatEnd=round(new_end,6),
                   match=stats.get('notes',0),quality=stats.get('score'),changes=len(s.get('changes',[])))
    print(uid,name,round(length,1),bpm,len(changed),stats.get('notes',0),len(s.get('changes',[])))
def reduce_midi(m,track):
    n=events(m.tracks[track],m.ticks_per_beat)
    ts={}
    for t in m.tracks:
        tick=0
        for e in t:
            tick+=e.time
            if e.type=='set_tempo':ts[tick/m.ticks_per_beat]=e.tempo/1e6
    ts.setdefault(0,ts[min(ts)])
    last=0;sec=0;prev=ts[0];knots=[]
    for x,p in sorted(ts.items()):
        sec+=(x-last)*prev
        knots.append([x,sec])
        prev=p;last=x
    knots.append([last+10000,sec+10000*prev])
    return n,knots
def billboard(extra=False):
    z=zipfile.ZipFile(tmp/'billboard-data.zip')
    for row in csv.DictReader((tmp/'billboard.csv').open(encoding='utf8')):
        yr=row['Year'];rank=row['Position'];k=yr+'_'+rank
        if k not in bb_pick or (k in bb_extra)!=extra:continue
        if extra and 'song-'+bb_pick[k] in rejected:continue
        path=f'bimmuda_dataset/{yr}/{rank}/{yr}_0{rank}_full.mid'
        buf=z.read('BiMMuDa-'+z.comment.decode()+'/'+path)
        if (tmp/f'bb{k}.mid').exists():assert (tmp/f'bb{k}.mid').read_bytes()==buf
        m=mido.MidiFile(file=io.BytesIO(buf))
        ti=max(range(len(m.tracks)),key=lambda i:sum(e.type=='note_on' for e in m.tracks[i]))
        notes,knots=reduce_midi(m,ti)
        meter=row['Time Signature 1']
        # Respect the metrical unit of the file, including triplet-based pop.
        slug=bb_pick[k]
        if slug=='perfect':
            # Local synced phrase markers (ref-song-perfect, rows 1 and 14)
            # place the two chorus entries 45.3 s apart. The source repeats
            # after 63 quarter beats, vs 72 at its unchanged 95 BPM.
            # Leave three more 6/8 bars for the band in the existing break.
            assert meter=='6/8' and len(knots)==2
            assert any(a==315 for a,*_ in notes) and max(b for a,b,*_ in notes if a<315)==303.25
            notes=[(a+9,b+9,*rest) if a>=315 else (a,b,*rest) for a,b,*rest in notes]
        author=row['Artist'].replace('Celine Dion','Céline Dion').replace('The Chainsmokers and Coldplay','The Chainsmokers & Coldplay')
        author={'Simon and Garfunkel':'Simon & Garfunkel','The Carpenters':'Carpenters',
                'Diana Ross and Lionel Richie':'Diana Ross & Lionel Richie'}.get(author,author)
        name="Stayin' Alive" if slug=='stayin-alive' else row['Title']
        source=f'BiMMuDa · {yr} 年榜第 {rank} 名，Madeline Hamilton 等人的完整旋律 MIDI。按主旋律轨整理，省略首尾空拍。'
        if slug in originals:source+=f'本版演唱：{author}，原唱：{originals[slug]}。'
        if slug=='hello-dolly':source+='路易斯·阿姆斯特朗录音版，音乐剧首演者为 Carol Channing。'
        if slug=='perfect':source+='按分句时间延长末次副歌前的间奏三小节，尾句沿用改编谱。'
        url=f'https://github.com/madelinehamilton/BiMMuDa/tree/{z.comment.decode()}/bimmuda_dataset/{yr}/{rank}'
        # Keep triplets on their own grid, with exact tempo changes between them.
        make(slug,name,author,'英语',notes,knots,'midi',source,url,meter,bb_tags.get(slug,''),grid=24,timingid='bb'+k,
             edition='翻唱版全谱' if slug in originals else '主旋律全谱')
def rock():
    from short_measures import fix
    z=zipfile.ZipFile(tmp/'rs200-timing.zip');zt=zipfile.ZipFile(tmp/'rock-t.zip')
    for keyname,(name,artist,aliases) in rock_pick.items():
        title,author=keyname.rsplit('_',1)
        kt=[[int(l.split()[1])*4,float(l.split()[0])] for l in zt.read('timing_data/'+title+'.tim').decode().strip().splitlines()]
        kt_inv=[[a,b] for b,a in kt]
        rows=np.loadtxt(io.BytesIO(z.read('rs200_melody_nlt/'+keyname+'.nlt')))
        pos=[(round(bounds(kt_inv,t)*24)/24,int(m)) for t,b,m,p in rows]
        # This corpus has onsets only. Leave breathing space between long phrases,
        # except for the final held note. Timing knots still follow the recording.
        notes=[]
        for i,(a,m) in enumerate(pos):
            gap=pos[i+1][0]-a if i+1<len(pos) else min(4,max(.5,kt[-1][0]-a))
            if i==len(pos)-1:dur=min(3,gap)
            elif gap<=1.25:dur=gap
            elif gap<=2.5:dur=gap-.25
            elif gap<=4:dur=gap-.5
            else:dur=min(3.,gap-.75)
            notes.append((a,a+dur,m))
        harmonies=harmonic(keyname,kt,kt_inv)
        source='Rolling Stone 200 · '+('David Temperley' if author=='dt'else 'Trevor de Clercq')+'。整条人声旋律，按原录音小节时钟和和弦，收音时长根据起音间隔估算。'
        make(title.replace('_','-'),name,artist,'英语',notes,kt,'section',source,
             'https://rockcorpus.midside.com/melodic_transcriptions.html',aliases=aliases,grid=24,harmonies=harmonies)
        uid=songs[-1]['id']
        fix(songs[-1],timings[uid],meta[uid])
def lakh():
    paths=json.loads((tmp/'lakh-index.json').read_text('utf8'))
    for k,(track,slug,name,artist,alias) in lakh_pick.items():
        m=mido.MidiFile(tmp/f'lm-{k}.mid')
        notes,knots=reduce_midi(m,track)
        source='Lakh MIDI Dataset · Colin Raffel，CC BY 4.0。取编配 MIDI 第 '+str(track+1)+' 轨完整旋律，省略首尾器乐段，速度参照该编配。'
        url='https://github.com/ryohey/lakh-midi/blob/d8f63a9e15551e038e09117c0a263214ea6cf8d1/'+urllib.parse.quote(paths[k])
        make(slug,name,artist,'英语',notes,knots,'midi',source,url,aliases=alias,grid=12,edition='全曲改编')
def indexed_lakh():
    js="""global.window=global;global.Wind={};require('./assets/recordings');
    const {tracks,lakh}=Wind.recordingIndex;
    console.log(JSON.stringify(tracks.filter(t=>t[2].startsWith('lm-')).map(
      ([title,artist,id,,meter])=>[id,title,artist,meter,...lakh[id]])));"""
    entries=json.loads(subprocess.check_output(['node','-e',js],cwd=root))
    index={row[0]:row[1:] for row in entries}
    with zipfile.ZipFile(tmp/'lakh-source.zip') as z:
        rev=z.comment.decode()
        assert rev=='d8f63a9e15551e038e09117c0a263214ea6cf8d1'
        for num,(slug,alias) in lm_extra.items():
            if 'song-'+slug in rejected:continue
            title,artist,meter,path,track,expected=index[f'lm-{num}']
            if num==621:title='Shape of My Heart'
            buf=z.read(f'lakh-midi-{rev}/'+path)
            # The public index addresses parsed channel parts, not SMF tracks.
            parse="""global.window=global;require('./core');require('./formats');
            const buf=require('node:fs').readFileSync(0);
            const part=Wind.files.readMIDI(buf,d=>d.parts[Number(process.argv[1])]);
            console.log(JSON.stringify([part.name,part.ns.map(n=>[n.t,n.end,n.m])]));"""
            label,raw=json.loads(subprocess.check_output(['node','-e',parse,str(track)],input=buf,cwd=root))
            notes=[]
            for n in sorted(raw,key=lambda x:(x[0],-x[2])):
                if notes and n[0]<notes[-1][1] and n[0]-notes[-1][0]<.055:
                    if n[2]>notes[-1][2]:notes[-1]=n
                else:notes.append(n)
            assert len(notes)==expected and re.search('vocal|melody',label,re.I),(num,label,len(notes))
            _,knots=reduce_midi(mido.MidiFile(file=io.BytesIO(buf)),0)
            source=f'Lakh MIDI Dataset · Colin Raffel，CC BY 4.0。取 {label} 声部完整旋律，省略首尾器乐段，速度参照该编配。'
            url=f'https://github.com/ryohey/lakh-midi/blob/{rev}/'+urllib.parse.quote(path)
            make(slug,title,artist,'英语',notes,knots,'midi',source,url,meter,alias,grid=12,edition='全曲改编')

def align_deck(notes):
    """Infer straight vs triplet spacing from intervals, before rounding starts.

    Decimal exports sometimes truncate every interval (e.g. .499 beats).
    Accumulating those errors moves the melody out of phase with the band.
    Only snap when *all* intervals are within .008 beat of a subdivision.
    """
    starts=np.array([a for a,b,m in notes])
    intervals=np.diff(starts)
    for grid in (8,12,24):
        steps=np.rint(intervals*grid)
        if min(steps)<1 or max(abs(steps/grid-intervals))>.008:continue
        beats=np.r_[0,np.cumsum(steps)]/grid+round(starts[0]*grid)/grid
        out=[(float(p),float(p+(b-a)),m)for p,(a,b,m)in zip(beats,notes)]
        assert max(abs(np.diff(beats)-intervals))<.008
        return out,grid
    # A handful of delayed phrase entries should not make the entire
    # piece switch to 24 ticks. Keep their actual timing in the solo data.
    for grid in (8,12):
        residual=abs(np.rint(intervals*grid)/grid-intervals)
        if np.mean(residual<.008)>.995 and max(residual)<.032:return notes,grid
    return notes,24

def community():
    paths=json.loads((tmp/'delta-index.json').read_text('utf8'))
    for k,(slug,name,artist,aliases) in delta_pick.items():
        d,notes=delta_data(k)
        notes,grid=align_deck(notes)
        bpm={30:131}.get(k,d['bpm'])
        source='Harmonica Deck 社区 · '+d['sharedBy']+' 的旋律改编。按整份数字谱转写，保留谱内间奏，速度'
        if bpm!=d['bpm']:source+='按原曲拍速资料换算。'
        else:source+='参考谱面标记。'
        if k==8:source+=' 按逐音间隔还原分拍，消除小数截断的累计偏差。'
        url='https://github.com/JikoSchnee/delta-harmonica-macro/blob/4ee62070cc4fb7b7ca8ae03b3a156e5e1b67bb04/'+urllib.parse.quote(paths[k])
        make(slug,name,artist,'日语',notes,linear(bpm),'reference' if bpm!=d['bpm'] else 'score',
            source,url,aliases=aliases,grid=grid,timingid='0jp' if k==2 else 'jp'+str(k),edition='全曲改编')

def extra_deck():
    """Add whole community scores after the fixed editions, without displacing them."""
    picks={
        43:('summer','菊次郎的夏天','久石让','日语','Summer 菊次郎 きくじろうのなつ Joe Hisaishi'),
        33:('kiki','海の見える街','久石让','日语',"看得见海的街道 魔女宅急便 Kiki's Delivery Service"),
        3:('one-last-kiss','One Last Kiss','宇多田光','日语','新世纪福音战士 EVA Evangelion 宇多田ヒカル Utada Hikaru'),
        25:('renai','恋愛サーキュレーション','花泽香菜','日语','恋爱循环 化物语 Renai Circulation 花澤香菜'),
        56:('tori-no-uta','鳥の詩','Lia','日语','鸟之诗 Air Tori no Uta'),
        28:('secret-base','secret base 〜君がくれたもの〜','ZONE','日语','未闻花名 那朵花 あの日見た花の名前を僕達はまだ知らない'),
        0:('city-of-stars','City of Stars','Ryan Gosling & Emma Stone','英语','爱乐之城 La La Land'),
        15:('duoyuan','多远都要在一起','邓紫棋','华语',''),
        22:('jiushiai','就是爱你','陶喆','华语',''),
        24:('xinzhong','心中的日月','王力宏','华语',''),
        20:('shilian','失恋阵线联盟','草蜢','华语',''),
        49:('yuai','雨爱','杨丞琳','华语',''),
        14:('keainvren','可爱女人','周杰伦','华语',''),
        16:('yequ','夜曲','周杰伦','华语',''),
        23:('caihong','彩虹','周杰伦','华语',''),
        26:('shiguangji','时光机','周杰伦','华语',''),
        47:('guiji','轨迹','周杰伦','华语',''),
        58:('longjuanfeng','龙卷风','周杰伦','华语','')}
    # Read the actual fixed catalog, never the previous build's world.js.
    # Use the same title normalization as search, including traditional forms.
    credits = """
    global.window=global;
    for(const f of ['core','library','assets/pop','catalog','easybook','assets/jay','assets/recordings','finder'])
      require('./'+f+'.js');
    const {world,picks}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
    const pair=([name,author])=>[Wind.finder.titleKey(name),Wind.finder.norm(author)];
    const fixed=[...Wind.library,...Wind.jaySongs].map(s=>[s.name,s.author]);
    console.log(JSON.stringify([[...fixed,...world].map(pair),picks.map(pair)]));
    """
    data=dict(world=[[s['name'],s['author']] for s in songs],picks=[v[1:3] for v in picks.values()])
    fixed,candidates=json.loads(subprocess.check_output(['node','-e',credits],input=dump(data).encode(),cwd=root))
    seen=set(map(tuple,fixed))
    paths=json.loads((tmp/'delta-index.json').read_text('utf8'))
    for (k,(slug,name,artist,lang,aliases)),pair in zip(picks.items(),map(tuple,candidates)):
        if pair in seen or sum(t==pair[0] for t,_ in seen)>=2:continue
        d,notes=delta_data(k)
        notes,grid=align_deck(notes)
        bpm=d['bpm']
        if len(notes)<=100 or (notes[-1][1]-notes[0][0])*60/bpm<=90:continue
        source='Harmonica Deck 社区 · '+d['sharedBy']+' 的旋律改编。按整份数字谱转写，保留谱内间奏，速度参考谱面标记。'
        # Some exports roll simultaneous chord tones a few milliseconds apart.
        # Retain the highest pitch and the original span, never add beats.
        solo=[]
        for a,b,m in notes:
            if solo and (a-solo[-1][0])*60/bpm<.08:
                first,_,pitch=solo[-1]
                solo[-1]=(first,b,max(pitch,m))
            else:
                solo.append((a,b,m))
        if len(solo)<=100:continue
        if len(solo)!=len(notes):source+=' 间隔不足 80 毫秒的密集起音合并，取高音。'
        url='https://github.com/JikoSchnee/delta-harmonica-macro/blob/4ee62070cc4fb7b7ca8ae03b3a156e5e1b67bb04/'+urllib.parse.quote(paths[k])
        make(slug,name,artist,lang,solo,linear(bpm),'score',source,url,
             meter=d['meter'],aliases=aliases,grid=grid,edition='全曲改编')
        meta['song-'+slug]['raw']=len(notes)
        if k in {43,33,3,56,28,0}:songs[-1]['category']='影视'
        seen.add(pair)

film={'shape-of-my-heart','endless-love','stayin-alive','against-all-odds','say-you-say-me','everything-i-do','must-have-been-love','bluebird','zenzenzense','my-heart','lemon','one-more-time','dango','gokuraku','see-you-again','always-love-you','one-last-kiss','yinweiaiqing','peiniduguo','guyongzhe','wuwen','wenwendexingfu','yiluxiangbei','haojiubujian'}
songs=[];timings={};meta={};phrasing={};links={}
def output():
    old_songs=load_old('world.js','worldSongs')
    repl={'jay-qinghuaci':'song-qinghuaci','pop-161':'song-xiangwo'}
    for item in old_songs:
        same=next((s for s in songs if key(item['name'])==key(s['name'])and key(item['author'])==key(s['author'])),None)
        if same:
            repl[item['id']]=same['id']
            same['aliases']+=' '+item['aliases']
    for old_id,d in load_old('editions.js','olderEditions').items():
        if d['target'] in repl:repl[old_id]=repl[d['target']]
    if '--check' in sys.argv:
        print('dry run',len(songs),len(repl));return
    write('world.js','/* Complete melody editions. Source details and attribution in SOURCES.md. */\n'+table('worldSongs',songs)+table('replacements',repl))
    write('world-timing.js',table('worldTiming',timings)+table('worldVoiceTiming',phrasing))
    write('tempo-notes.js',table('tempoNotes',links))
    write('editions.js',table('olderEditions',{}))
    (tmp/'world-audit.json').write_text(dump(meta),'utf8')
    (tmp/'world-list.json').write_text(dump([{k:s[k]for k in ['name','author','id']}for s in songs]),'utf8')
    print('prepared',Counter(s['lang']for s in songs),'replacements',len(repl),'inflections',len(phrasing))
if __name__=='__main__':
    from lead_sheets import close_editions
    from anchored_melody import word_editions
    from mandarin_editions import add_songs
    billboard();rock();lakh();community()
    close_editions(make,linear,delta_data)
    word_editions(make)
    add_songs(make)
    from bluebird_edition import add_bluebird
    add_bluebird(make,linear)
    extra_deck()
    billboard(extra=True);indexed_lakh()
    assert len({s['id'] for s in songs})==len(songs)
    output()
