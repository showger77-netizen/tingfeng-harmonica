"""Search-only metadata and fixed paths for complete melody retrieval.
Heat is the sum of the public regional daily chart totals, not lifetime streams.
"""
from song_build import *
import html,csv,unicodedata,gzip
from collections import defaultdict
from pypinyin import lazy_pinyin
han={a:b.split()[0] for l in (tmp/'cnchars.txt').read_text('utf8').splitlines() if l and not l.startswith('#') and '\t'in l for a,b in [l.split('\t')[:2]] if len(a)==1 and a!=b.split()[0] and 0x3400<=ord(a)<0xa000}
def simp(s):return ''.join(han.get(c,c)for c in s)
def norm(s):return re.sub(r'[\W_]','',unicodedata.normalize('NFKD',simp(s).casefold()))
def tidy(s):
    s=html.unescape(s).strip()
    s=re.sub(r'(?i)\s*(?:[（(【\[]|\s[-–—] )\s*(?:《|電[影視]|電玩|動畫|劇集|影视|电影|电视剧|影集|插曲|主题曲|主題曲|片尾曲|片頭曲|[a-z]*主唱|feat\.|ft\.|with |from |the motion picture|remaster|radio edit|original (?:mix|version)|\d{4} remaster|taylor.s version|single version|album version|bonus track|movie ver|[a-z]+ ver\.).*','',s).strip()
    return s
names=[]
for row in (root/'tests/artist-aliases.tsv').read_text('utf8').splitlines():
    if row.strip():names.append(row.split('\t'))
more="""张惠妹 A-Mei_Chang aMEI
周深 Zhou_Shen
蔡依林 JOLIN
萧亚轩 Elva_Hsiao 蕭亞軒
李健 Li_Jian
林俊杰 JJ_Lin 林俊傑
韩磊 Han_Lei
周华健 Emil_Chau
吴青峰 Wu_Qing_Feng 吳青峰
陈晓东 Daniel_Chan 陳曉東
方大同 Khalil_Fong
许茹芸 Valen_Hsu
张韶涵 Angela_Chang
戴爱玲 Princess_Ai
丁当 Della 丁噹
曹格 Gary_Chaw
吴克群 Kenji_Wu
李玖哲 Nicky_Lee
萧煌奇 Ricky_Hsiao
艾怡良 Eve_Ai
宇宙人 Cosmos_People
蔡健雅 Tanya_Chua
邓紫棋 G.E.M.邓紫棋 G.E.M.鄧紫棋
理想混蛋 Bestards
艾薇儿 Avril_Lavigne
陈柏宇 Jason_Chan
林家谦 Terence_Lam
李幸倪 Gin_Lee
姜涛 Keung_To
卫兰 Janice_Vidal
麦浚龙 Juno_Mak
胡鸿钧 Hubert_Wu
周柏豪 Pakho_Chau
刘惜君 Sara_Liu
陈奕迅 E神
周杰伦 杰伦 JayChou
蔡旻佑 Evan_Yo
徐佳莹 LaLa_Hsu Lala_Hsu
林志玲 Lin_Chi-ling
陈势安 Andrew_Tan
于文文 Kelly_Yu
曾沛慈 Pets_Tseng
陈零九 Nine_Chen
八三夭 831
孙盛希 Shi_Shi
黄丽玲 A-Lin
王心凌 Cyndi_Wang
飞儿乐团 F.I.R._飞儿乐团 F.I.R.
王力宏 Wang_Leehom
五月天 May_Day
邓丽君 Teng_Teresa
久石让 久石譲 久石讓 Hisaishi_Joe
花泽香菜 花澤香菜 Kana_Hanazawa 香菜
菅田将晖 SUDA_MASAKI
茶太 Chata
Yorushika ヨルシカ 夜鹿
ZUTOMAYO ずっと真夜中でいいのに。 永远是深夜有多好
初音未来 Hatsune_Miku 初音ミク 黒うさP
和田光司 和田光司 Koji_Wada
高桥洋子 高橋洋子 Yoko_Takahashi
山崎将义 山崎まさよし 山崎将義 Masayoshi_Yamazaki
米津玄师 八爷 米津玄師 Kenshi_Yonezu Yonezu_Kenshi
RADWIMPS 拉德温普斯
YOASOBI 夜游
Aimer エメ
GARNiDELiA 美依礼芽
Céline_Dion Celine_Dion
Simon_&_Garfunkel Simon_and_Garfunkel 西蒙和加芬克尔
John_Denver 约翰丹佛
Fools_Garden Fool's_Garden 愚人花园
Eagles 老鹰乐队 The_Eagles
Carpenters 卡朋特 The_Carpenters
John_Lennon 约翰列侬
Queen 皇后乐队
John_Legend 约翰传奇
James_Blunt 詹姆斯布朗特
Charlie_Puth 断眉
OneRepublic 共和世代
Backstreet_Boys 后街男孩
ABBA 阿巴合唱团
The_Weeknd 盆栽哥
The_Beatles 甲壳虫 披头士乐队
The_Chainsmokers 烟鬼组合
Taylor_Swift 泰勒 泰勒丝 霉霉
Adele 阿黛儿
Eric_Clapton 埃里克克莱普顿
Bob_Dylan 鲍勃迪伦
Michael_Jackson 迈克尔杰克逊 MJ
Whitney_Houston 惠特尼休斯顿
Elvis_Presley 猫王"""
names.extend([[p.replace('_',' ') for p in l.split()]for l in more.splitlines()])
aliases=defaultdict(list);lookup={}
for row in names:
    name=lookup.get(norm(row[0]),row[0])
    for v in row:
        if v!=name and v not in aliases[name]:aliases[name].append(v)
        lookup[norm(v)]=name
def singer(s):return lookup.get(norm(s),s.strip())
exclusions=re.compile(r'(?i)(?:\b(live|remix|instrumental|edit|karaoke|acoustic|version|sped up|slowed|mashup|cover|medley|rehearsal|outtake|snippet|reprise|preview|tribute|demo)\b|純音樂|翻唱|伴奏|现场|演唱会|片段|選段|选段|抖音|热歌串烧|改编版)')
def album_version(t):return bool(exclusions.search(tidy(t)))
hot={}
def add(title,artist,streams=0,flag=0):
    t=tidy(title);a=singer(html.unescape(artist))
    if not t or not a or len(t)>78 or len(a)>78 or album_version(t) or '\x00' in t:return
    key=norm(t),norm(a)
    if not all(key):return
    if key not in hot:hot[key]=[t,a,0,0]
    if flag>=2:hot[key][0]=t
    hot[key][2]+=int(streams)
    hot[key][3]=max(hot[key][3],flag)
def chart():
    pattern=re.compile(r'<a href="../artist/[^"]+">([^<]+)</a> - <a href="../track/[^"]+">([^<]+)</a>.*?<td>([\d,]+)</td>\s*</tr>',re.S)
    for name in ('tw','hk','jp','us'):
        s=(tmp/f'kw-{name}.html').read_text('utf8')
        rows=pattern.findall(s)
        assert len(rows)>5000
        for i,(artist,title,streams) in enumerate(rows):
            if i<4200 or norm(artist) in lookup:add(title,artist,int(streams.replace(',','')))
    for name in ('q_applecharts','applejp','appleus'):
        data=json.loads((tmp/f'{name}.json').read_text('utf8'))['feed']
        for r in data['results']:add(r['name'],r['artistName'],flag=1)
    for line in (root/'tests/frequent-songs.txt').read_text('utf8').splitlines():
        a,*titles=line.replace('_','\x01').split()
        for title in titles:add(title.replace('\x01',' '),a.replace('\x01',' '),flag=2)
def heat(title,artist):return hot.get((norm(title),norm(singer(artist))),['','',0,0])[2]

def billboard():
    z=zipfile.ZipFile(tmp/'billboard-data.zip');paths=set(z.namelist())
    for r in csv.DictReader((tmp/'billboard.csv').open(encoding='utf8')):
        y,p=r['Year'],r['Position']
        if not re.fullmatch('[1-5][ab]?',p):continue
        path=f'BiMMuDa-{z.comment.decode()}/bimmuda_dataset/{y}/{p}/{y}_0{p}_full.mid'
        if path not in paths:continue
        info=z.getinfo(path)
        mid=f'bb-{y}-{p}'
        title=r['Title'];author=r['Artist'].replace('Celine Dion','Céline Dion').replace('The Chainsmokers and Coldplay','The Chainsmokers & Coldplay')
        if not title or not author:continue
        yield [title,author,mid,round(float(r['BPM 1']or 120)),r['Time Signature 1'],0,info.file_size]
def pop():
    keep=set((root/'tests/network-pop.txt').read_text('utf8').split())
    data=load_old('pop.js','popRows')
    previous={r['id']:r for r in json.loads((tmp/'pop-timing.json').read_text('utf8'))['details']}
    z=zipfile.ZipFile(tmp/'pop-source.zip')
    for id,title,author,root_note,bpm,meter,*etc in data:
        if id not in keep or not author:continue
        src=previous['pop-'+id]
        if src['seconds']<140:continue
        size=z.getinfo(f'POP909-Dataset-master/POP909/{id}/{id}.mid').file_size
        yield [title,singer(author),'pop-'+id,src['bpm'],meter,round(src['seconds']),size]
reversed_names={'John Elton':'Elton John','Jackson Michael':'Michael Jackson','Sinatra':'Frank Sinatra','McCartney':'Paul McCartney',
 'Holly Buddy':'Buddy Holly','Collins Phil':'Phil Collins','Michael George':'George Michael','Brooks Garth':'Garth Brooks',
 'Turner Tina':'Tina Turner','Joel Billy':'Billy Joel','Dylan Bob':'Bob Dylan','Stewart Rod':'Rod Stewart','Clapton Eric':'Eric Clapton',
 'Swift Taylor':'Taylor Swift','Adams Bryan':'Bryan Adams','Springsteen Bruce':'Bruce Springsteen','Wonder Stevie':'Stevie Wonder',
 'Presley Elvis':'Elvis Presley','Carey Mariah':'Mariah Carey','Houston Whitney':'Whitney Houston','Dion Celine':'Céline Dion',
 'Queen Freddie':'Freddie Mercury','Denver John':'John Denver','The Eagles':'Eagles','John Denver':'John Denver',
 'Spears Britney':'Britney Spears','Duran Duran':'Duran Duran','The Carpenters':'Carpenters','Fool\'s Garden':'Fools Garden',
 'The Rolling Stones':'The Rolling Stones','Richie Lionel':'Lionel Richie','Costello Elvis':'Elvis Costello','Pink Floyd':'Pink Floyd'}
famous=set("""ABBA|The Beatles|Queen|Michael Jackson|Eagles|Fleetwood Mac|Green Day|Bee Gees|The Police|Nirvana|The Rolling Stones|Céline Dion|Celine Dion|Whitney Houston|Mariah Carey|Elton John|Madonna|U2|Sting|Elvis Presley|Westlife|Richard Marx|Bon Jovi|The Beach Boys|Oasis|Pink Floyd|The Corrs|Roxette|Phil Collins|Backstreet Boys|Billy Joel|Carpenters|Frank Sinatra|John Denver|Bryan Adams|Bob Dylan|John Lennon|Paul McCartney|Scorpions|Eric Clapton|George Michael|The Cranberries|Coldplay|Simon & Garfunkel|Aerosmith|Britney Spears|Avril Lavigne|Stevie Wonder|Lionel Richie|Rod Stewart|Linkin Park|Guns N' Roses|Louis Armstrong|The Mamas & the Papas|The Carpenters|Michael Learns to Rock|Billy Ocean|David Bowie|A-ha|Ray Charles|Bee Gees|Toto|Take That|Bruno Mars|Cher|Adele|The Doors|The Who|Destiny's Child|Bob Marley|Radiohead|Norah Jones|Bonnie Tyler|Bruce Springsteen|Savage Garden|Robbie Williams|Tina Turner|Shania Twain|Eurythmics|Cyndi Lauper|The Platters|Cliff Richard|Bread|Ricky Martin|Metallica|Led Zeppelin|Dire Straits|George Harrison|The Monkees|Buddy Holly|Elvis Costello|Bob Dylan|Tears for Fears|Air Supply|Bette Midler|Boyzone|The Shadows|Frankie Valli|The Temptations|Chicago|Genesis|Wham!|Bobby Vinton|Fools Garden|Van Morrison|Styx|The Kinks|Boney M.|Donna Summer|Barry Manilow|Toni Braxton|Paul Simon|Carole King|The Everly Brothers|R.E.M.|Beach Boys""".split('|'))
def lakh():
    rows=[json.loads(l) for l in (tmp/'lakh-screen.jsonl').read_text('utf8').splitlines()]
    z=zipfile.ZipFile(tmp/'lakh-source.zip')
    selected={}
    for path,index,seconds,attacks,bpm,meter,label,quality in rows:
        _,artist,file=path.split('/')
        artist=reversed_names.get(artist,artist)
        name=re.sub(r'(?:\.\d+)?\.mid$','',file,flags=re.I).replace('_',' ').strip()
        if album_version(name) or len(name)>75 or len(artist)>76:continue
        if quality<82 or seconds<118 or not re.search('[A-Za-z]',name):continue
        p=norm(name),norm(singer(artist))
        if artist not in famous and p not in hot:continue
        weight=quality+min(10,seconds/25)+min(6,attacks/65)
        if p not in selected or selected[p][0]<weight:
            selected[p]=weight,path,index,attacks,seconds,bpm,meter,name,artist
    for (a,b),(_,path,idx,count,span,bpm,meter,title,by) in sorted(selected.items()):
        size=z.getinfo(f'lakh-midi-{z.comment.decode()}/'+path).file_size
        yield [title,by,path,round(bpm),meter,round(span),size,idx,count]
def build():
    chart()
    local=load_old('jay.js','jaySongs')+json.loads((tmp/'world-list.json').read_text('utf8')) if (tmp/'world-list.json').exists() else load_old('jay.js','jaySongs')
    present={(norm(x['name']),norm(singer(x['author'])))for x in local}
    included=set((root/'tests/pop-selection.txt').read_text('utf8').split())
    for ident,title,artist,*_ in load_old('pop.js','popRows'):
        if ident in included:present.add((norm(title),norm(singer(artist))))
    chosen=[];paths={}
    # Incomplete source tracks (including an unexpectedly long release in the vocal track).
    failed={'bb-1963-5','bb-2005-2','bb-1984-1','pop-235'}
    bad=tmp/'midi-failed.json'
    if bad.exists():failed.update(json.loads(bad.read_text('utf8')))
    for title,author,res,bpm,meter,duration,size,*part in [*pop(),*billboard(),*lakh()]:
        pair=norm(title),norm(singer(author))
        if pair in present or res in failed:continue
        present.add(pair)
        if part:
            key='lm-'+str(len(paths))
            paths[key]=[res,*part]
        else:key=res
        chosen.append([title,author,key,bpm,meter,duration,size])
    hotRows=sorted(hot.values(),key=lambda r:(-r[2],-r[3],r[0]))
    for r in hotRows:r[2]=round(r[2]/1000)
    tx=set(''.join(row[0]+row[1]for row in hotRows+chosen))
    tx.update(''.join(row[0]+row[1] for row in hotRows))
    tx.update(''.join(aliases))
    tx.update(''.join(simp(c) for c in list(tx)))
    py={c:lazy_pinyin(c)[0]for c in sorted(tx) if '\u4e00'<=c<='\u9fff'}
    index=dict(han=han,py=py,aliases=aliases,hits=hotRows,tracks=chosen,lakh=paths)
    write('recordings.js',table('recordingIndex',index))
    print('titles & singers',len(hotRows),'searchable artists',len(set(v[1]for v in hotRows)),'tracks',Counter(r[2].split('-')[0] for r in chosen))
    print('alias groups',len(aliases),'compressed bytes',len(gzip.compress(dump(index).encode())))
if __name__=='__main__':build()
