"""Curated English and Japanese lead-sheet excerpts derived from Sheet Sage (CC BY-NC-SA 3.0).
Keep one melodic excerpt per artist/title, together with its own harmony and attribution.
"""
from pathlib import Path
from urllib.parse import unquote
from statistics import median
from collections import Counter
from itertools import accumulate
from world_additions import additional,DUPLICATES,EDITIONS,CANONICAL
from joined_sections import PAIRS,UPGRADES,joined
import sys,gzip,json,re,math,hashlib
sys.stdout.reconfigure(encoding='utf8')
ROOT=Path(__file__).resolve().parents[1]
tmp=ROOT/'tests/results'
sys.path.insert(0,str(tmp/'musicdeps'))
from pypinyin import lazy_pinyin
source=(tmp/'hook-source.json.gz').read_bytes()
assert hashlib.sha256(source).hexdigest()=='917b7cd58f5f4e07d6c36acf7bfad958c99ee05472dab3555399141094698e0c'
if 'sections' in sys.argv:
    from build_world_timing import records as read_records
    records=dict(read_records(tmp/'hook-source.json.gz',PAIRS.keys()|UPGRADES.keys()))
else:
    records=json.loads(gzip.decompress(source))
# Exact artist tags used by the source. Display name and alternate names/search terms.
ARTISTS="""
the-beatles|The Beatles|披头士 甲壳虫 乐队
ed-sheeran|Ed Sheeran|黄老板 艾德希兰 艾德·希兰
taylor-swift|Taylor Swift|泰勒·斯威夫特 泰勒 霉霉 TaylorSwift
adele|Adele|阿黛尔 阿黛儿
westlife|Westlife|西城男孩
backstreet-boys|Backstreet Boys|后街男孩 BSB
the-carpenters|Carpenters|卡朋特 卡彭特 木匠兄妹
celine-dion|Céline Dion|席琳迪翁 Celine Dion
john-denver|John Denver|约翰丹佛
eagles|Eagles|老鹰乐队
the-eagles|Eagles|老鹰乐队
coldplay|Coldplay|酷玩乐队
queen|Queen|皇后乐队
john-lennon|John Lennon|约翰列侬
paul-mccartney|Paul McCartney|保罗麦卡特尼
elvis-presley|Elvis Presley|猫王 埃尔维斯
tom-jones|Tom Jones|汤姆琼斯
bruno-mars|Bruno Mars|火星哥 布鲁诺马尔斯
maroon-5|Maroon 5|魔力红
lady-gaga|Lady Gaga|嘎嘎小姐
lady-gaga-and-bradley-cooper|Lady Gaga & Bradley Cooper|一个明星的诞生
michael-jackson|Michael Jackson|迈克尔杰克逊 迈克尔·杰克逊 MJ
mariah-carey|Mariah Carey|玛丽亚凯莉 玛利亚凯莉
leonard-cohen|Leonard Cohen|莱昂纳德科恩
simon-and-garfunkel|Simon & Garfunkel|西蒙和加芬克尔
elton-john|Elton John|埃尔顿约翰
bob-dylan|Bob Dylan|鲍勃迪伦
whitney-houston|Whitney Houston|惠特尼休斯顿
george-michael|George Michael|乔治迈克尔
wham|Wham!|威猛乐队
avril-lavigne|Avril Lavigne|艾薇儿
britney-spears|Britney Spears|小甜甜 布兰妮
katy-perry|Katy Perry|水果姐 凯蒂佩里
ariana-grande|Ariana Grande|A妹 爱莉安娜格兰德
justin-bieber|Justin Bieber|贾斯汀比伯
billie-eilish|Billie Eilish|碧梨 比莉艾利什
lana-del-rey|Lana Del Rey|打雷姐 拉娜德雷
sia|Sia|希雅
selena-gomez|Selena Gomez|赛琳娜戈麦斯
charlie-puth|Charlie Puth|断眉 查理普斯
charlie-puth-ft-selena-gomez|Charlie Puth & Selena Gomez|断眉 赛琳娜
sam-smith|Sam Smith|萨姆史密斯
shawn-mendes|Shawn Mendes|萌德 肖恩蒙德兹
john-legend|John Legend|约翰传奇
beyonce|Beyoncé|Beyonce 碧昂丝
rihanna|Rihanna|蕾哈娜
the-weeknd|The Weeknd|盆栽哥
jason-mraz|Jason Mraz|杰森玛耶兹
norah-jones|Norah Jones|诺拉琼斯
james-blunt|James Blunt|詹姆斯布朗特
christina-perri|Christina Perri|克里斯蒂娜佩里
linkin-park|Linkin Park|林肯公园
green-day|Green Day|绿日乐队
oasis|Oasis|绿洲乐队
radiohead|Radiohead|电台司令
one-direction|One Direction|单向组合
onerepublic|OneRepublic|共和时代 共和乐队
imagine-dragons|Imagine Dragons|梦龙乐队
owl-city|Owl City|猫头鹰之城
the-cranberries|The Cranberries|小红莓 卡百利
bon-jovi|Bon Jovi|邦乔维
abba|ABBA|阿巴合唱团
bee-gees|Bee Gees|比吉斯
the-beach-boys|The Beach Boys|海滩男孩
the-rolling-stones|The Rolling Stones|滚石乐队
aerosmith|Aerosmith|空中铁匠
guns-n-roses|Guns N' Roses|枪炮与玫瑰
nirvana|Nirvana|涅槃乐队
pink-floyd|Pink Floyd|平克弗洛伊德
the-script|The Script|手创乐团
u2|U2|U2乐队
billy-joel|Billy Joel|比利乔尔
david-bowie|David Bowie|大卫鲍伊
frank-sinatra|Frank Sinatra|弗兰克辛纳屈
louis-armstrong|Louis Armstrong|路易斯阿姆斯特朗
ray-charles|Ray Charles|雷查尔斯
stevie-wonder|Stevie Wonder|史蒂夫汪达
madonna|Madonna|麦当娜
miley-cyrus|Miley Cyrus|麦莉赛勒斯
kelly-clarkson|Kelly Clarkson|凯莉克莱森
carly-rae-jepsen|Carly Rae Jepsen|卡莉蕾吉普森
one-ok-rock|ONE OK ROCK|
fools-garden|Fools Garden|愚人花园
daniel-powter|Daniel Powter|丹尼尔
alan-walker|Alan Walker|艾伦沃克
avicii|Avicii|艾维奇
the-chainsmokers|The Chainsmokers|烟鬼组合
passenger|Passenger|旅人
bruno-mars-and-anderson-paak|Silk Sonic|火星哥
disney|Disney|迪士尼 迪斯尼
disney-jodi-benson|Jodi Benson|迪士尼
idina-menzel|Idina Menzel|冰雪奇缘 伊迪娜门泽尔
michael-buble|Michael Bublé|Michael Buble 麦可布雷
carpenters|Carpenters|卡朋特
the-lumineers|The Lumineers|路明尼尔
richard-marx|Richard Marx|理查德马克斯
demi-lovato|Demi Lovato|黛米洛瓦托
kelly-rowland|Kelly Rowland|凯莉罗兰
george-harrison|George Harrison|乔治哈里森
lady-antebellum|Lady A|Lady Antebellum
the-police|The Police|警察乐队
enya|Enya|恩雅
"""
JAPANESE="""
joe-hisaishi|久石让|久石譲 Joe Hisaishi Hisaishi Jo ひさいしじょう 宫崎骏
kenshi-yonezu|米津玄师|米津玄師 Kenshi Yonezu Yonezu Kenshi よねづけんし 八爷
radwimps|RADWIMPS|野田洋次郎
ikimono-gakari|生物股长|いきものがかり 生物股長 Ikimonogakari 吉冈圣惠
yoko-takahashi|高桥洋子|高橋洋子 Takahashi Yoko Yoko Takahashi
kyu-sakamoto|坂本九|Kyu Sakamoto Sakamoto Kyu
ryuchi-sakamoto|坂本龙一|坂本龍一 Ryuichi Sakamoto 教授
ryuichi-sakamoto|坂本龙一|坂本龍一 Ryuichi Sakamoto 教授
mariya-takeuchi|竹内玛莉亚|竹内まりや 竹内玛利亚 Mariya Takeuchi City Pop
tatsuro-yamashita|山下达郎|山下達郎 Tatsuro Yamashita City Pop
yui|YUI|吉冈唯 吉岡唯
kana-boon|KANA-BOON|谷口鲔
kana-hanazawa-satoru-kousaki-meg-rock|花泽香菜|花澤香菜 Kana Hanazawa Hanazawa Kana
yorushika|ヨルシカ|Yorushika 夜鹿
lisa|LiSA|织部里沙 織部里沙
tk|TK|凛として時雨 北嶋徹
kouji-wada|和田光司|和田光司 Koji Wada Kouji Wada
akb48|AKB48|AKB
fujii-kaze|藤井风|藤井風 Fujii Kaze
mika-nakashima|中岛美嘉|中島美嘉 Mika Nakashima
maaya-sakamoto|坂本真绫|坂本真綾 Maaya Sakamoto
utada-hikaru|宇多田光|宇多田ヒカル Utada Hikaru Hikaru Utada
hikaru-utada|宇多田光|宇多田ヒカル Utada Hikaru Hikaru Utada
supercell|supercell|ryo
ryo|ryo|supercell 初音未来 初音ミク
nana-mizuki|水树奈奈|水樹奈々 Nana Mizuki
perfume|Perfume|电音香水
the-blue-hearts|THE BLUE HEARTS|蓝心乐队
kalafina|Kalafina|梶浦由记
yuki-kajiura|梶浦由记|梶浦由紀 Yuki Kajiura
linked-horizon|Linked Horizon|Revo
unison-square-garden|UNISON SQUARE GARDEN|USG
aya-hirano|平野绫|平野綾 Aya Hirano
kikuo|Kikuo|きくお
scandal|SCANDAL|日本女子乐队
one-piece|北谷洋|きただにひろし Kitadani Hiroshi Hiroshi Kitadani
gackt|GACKT|神威乐斗
takahashi-yu|高桥优|高橋優 Yu Takahashi
shiro-sagisu|鹭巢诗郎|鷺巣詩郎 Shiro Sagisu
akira-yamaoka|山冈晃|山岡晃 Akira Yamaoka
"""
# Human-readable titles and popular translations. Only entries present in the source are used.
NAMES="""
merry-go-round-of-life|人生のメリーゴーランド|人生的旋转木马 人生的旋轉木馬 哈尔的移动城堡 Jinsei no merry go round Howls Moving Castle
path-of-the-wind---totoro|風のとおり道|风之甬道 风之通道 龙猫 となりのトトロ Kaze no Toorimichi
princess-mononoke-theme|もののけ姫|幽灵公主 魔法公主 Mononoke Hime
spirited-away-main-theme|千と千尋の神隠し|千与千寻 千与千寻主题 电影 Sen to Chihiro no Kamikakushi
blue-bird|ブルーバード|青鸟 青鳥 Blue Bird Buruu Baado 火影忍者 疾风传 Naruto
naruto-opening-bluebird|ブルーバード|青鸟 青鳥 Blue Bird Buruu Baado 火影忍者 疾风传 Naruto
sillhouette|シルエット|剪影 火影忍者 疾风传 Silhouette Shiruetto Naruto
zenzenzense|前前前世|你的名字 君の名は Zen Zen Zense
nandemonaiya|なんでもないや|没什么大不了 没什么大不了的 你的名字 君の名は Nandemonaiya
running-with-hina|陽菜と、走る帆高|天气之子 天気の子 Hina to Hashiru Hodaka
kaishin-no-ichigeki|会心の一撃|会心一击 Kaishin no Ichigeki
a-cruel-angels-thesis|残酷な天使のテーゼ|残酷天使的行动纲领 残酷天使 新世纪福音战士 EVA Zankoku na Tenshi no Teeze
neon-genesis-evangelion---souls-refrain|魂のルフラン|魂之轮回 新世纪福音战士 EVA Tamashii no Refrain
sukiyaki|上を向いて歩こう|昂首向前走 寿喜烧 Ue o Muite Arukou
merry-christmas-mr-lawrence|Merry Christmas, Mr. Lawrence|圣诞快乐劳伦斯先生 戦場のメリークリスマス 战场上的快乐圣诞
bibo-no-aozora|美貌の青空|美貌的青空
plastic-love|Plastic Love|プラスティック・ラブ 塑料爱情 塑胶爱情
sugar-song-and-bitter-step---kekkai-sensen-ed|シュガーソングとビターステップ|血界战线 Sugar Song and Bitter Step
renai-circulation--bakemonogatari-op4|恋愛サーキュレーション|恋爱循环 千石抚子 化物语 Renai Circulation
peace-sign---boku-no-hero-academia-op-2|ピースサイン|和平标志 Peace Sign 我的英雄学院
wooden-doll|WOODEN DOLL|木偶
loser|LOSER|败者
vivi|vivi|米津玄师
butter-fly|Butter-Fly|数码宝贝 数码暴龙 数码兽 Digimon 蝴蝶
unravel|unravel|东京喰种 东京食尸鬼 東京喰種
guren-no-yumiya|紅蓮の弓矢|红莲的弓矢 进击的巨人 Guren no Yumiya
kimi-no-shiranai-monogatari|君の知らない物語|你所不知道的故事 化物语 Kimi no Shiranai Monogatari
melt|メルト|融化 初音未来 初音ミク Meruto
black-rock-shooter|ブラック★ロックシューター|黑岩射手 初音未来
kimi-no-gin-no-niwa|君の銀の庭|你的银之庭院 魔法少女小圆
magia|Magia|魔法少女小圆 魔法少女まどか
decretum---puella-magi-madoka-magica|Decretum|魔法少女小圆
again|again|钢之炼金术师
nan-nan|何なんw|什么啊 Nan Nan
say-it|言って。|说吧 言って Itte
oath-sign-|oath sign|Fate Zero
catch-the-moment|Catch the Moment|刀剑神域
hikari|光|王国之心 Hikari
doyoubi-no-koibito|土曜日の恋人|星期六的恋人 Doyoubi no Koibito
amaku-kiken-na-kaori|あまく危険な香り|甜蜜危险的香气
linda-linda|リンダリンダ|Linda Linda
genjitsu-to-iu-na-no-kaibutsu-to-tatakau-monotachi|現実という名の怪物と戦う者たち|与名为现实的怪物战斗的人们 爆漫王 食梦者
silent-hill-theme|Silent Hill Theme|寂静岭 主题曲 サイレントヒル
hare-hare-yukai---the-melancholy-of-haruhi-ed1|ハレ晴レユカイ|晴天好心情 凉宫春日的忧郁 涼宮ハルヒの憂鬱 Hare Hare Yukai
welcome-to-the-star-inn|ようこそ星のお宿|欢迎来到星之旅馆 Welcome to the Star Inn
nobore-susume-takai-tou|のぼれ！すすめ！高い塔|爬吧前进吧高塔
mobile-suit-gundam-seed---find-the-way|FIND THE WAY|机动战士高达 SEED 機動戦士ガンダム
ichiban-kirei-na-watashi-wo|一番綺麗な私を|最美的我 Ichiban Kirei na Watashi wo
corpse-dance|しかばねの踊り|尸骸之舞 Shikabane no Odori
and-then-you-became-the-moon|そして君は月になった|然后你成了月亮
o-light|光よ|光啊 Hikari yo
red-riding-hoods-wolf|赤ずきんの狼|小红帽的狼
komm-susser-todd|Komm, süsser Tod|来吧甜蜜的死亡 新世纪福音战士 EVA
evangelion---les-betes|Les Bêtes|新世纪福音战士 EVA
dancing-in-the-velvet-moon---vampire-rosario|Dancing in the Velvet Moon|十字架与吸血鬼
attack-on-titan-opening-theme-2-jiyu-no-tsubasa|自由の翼|自由之翼 进击的巨人 Jiyuu no Tsubasa
requiem-der-morgenrote|暁の鎮魂歌|晓之镇魂歌 进击的巨人 Akatsuki no Requiem
if-everything-within-these-walls-were-one-house|もしこの壁の中が一軒の家だとしたら|如果墙内是一户人家 进击的巨人 Moshi kono kabe no naka ga ikken no ie da to shitara
moshi-kono-kabe-no-naka-ga-ikken-no-ie-da-to-shita|もしこの壁の中が一軒の家だとしたら|如果墙内是一户人家 进击的巨人 Moshi kono kabe no naka ga ikken no ie da to shitara
keep-tryin|Keep Tryin’|宇多田光
sweet-donuts|スウィートドーナッツ|甜甜圈
on-the-precipice-of-defeat|On the Precipice of Defeat|死神 境界 BLEACH
symposium-magarum|Symposium Magarum|魔法少女小圆 魔法少女まどか☆マギカ
chocolate-disco|チョコレイト・ディスコ|巧克力迪斯科 Chocolate Disco
polyrhythm|ポリリズム|复节奏 Polyrhythm
computer-city|コンピューターシティ|电脑都市
ponytail-to-shushu|ポニーテールとシュシュ|马尾与发圈
heavy-rotation|ヘビーローテーション|无限重播 Heavy Rotation
negaigoto-no-mochigusare|願いごとの持ち腐れ|空有愿望
aishite|愛して愛して愛して|爱我爱我爱我 Aishite
ame-ga-furu|雨が降る|下雨了
loop|ループ|翼年代记 Loop
snow-flower|雪の華|雪之华 Yuki no Hana
take-me-home---country-roads|Take Me Home, Country Roads|乡村路带我回家 乡村路
take-me-home-country-roads|Take Me Home, Country Roads|乡村路带我回家 乡村路
let-it-be|Let It Be|顺其自然 让它去 随它吧
yesterday|Yesterday|昨天 昨日
hey-jude|Hey Jude|嘿朱迪 嘿裘德
yesterday-once-more|Yesterday Once More|昨日重现
my-heart-will-go-on|My Heart Will Go On|我心永恒 泰坦尼克号 Titanic
hotel-california|Hotel California|加州旅馆
cant-help-falling-in-love|Can’t Help Falling in Love|情不自禁坠入爱河
i-cant-help-falling-in-love|Can’t Help Falling in Love|情不自禁坠入爱河
lemon-tree|Lemon Tree|柠檬树
love-story|Love Story|爱情故事
a-thousand-years|A Thousand Years|千年之恋 暮光之城
let-it-go|Let It Go|随它吧 冰雪奇缘 Frozen
stay-with-me|Stay with Me|留在我身边
see-you-again|See You Again|再见 速度与激情
a-whole-new-world|A Whole New World|全新的世界 阿拉丁
beauty-and-the-beast|Beauty and the Beast|美女与野兽
can-you-feel-the-love-tonight|Can You Feel the Love Tonight|今夜爱无限 狮子王
someone-like-you|Someone Like You|像你一样的人
rolling-in-the-deep|Rolling in the Deep|坠入深渊
the-sound-of-silence|The Sound of Silence|寂静之声
sound-of-silence|The Sound of Silence|寂静之声
my-love|My Love|我的爱
i-want-it-that-way|I Want It That Way|我心只要你
dont-stop-me-now|Don’t Stop Me Now|
bohemian-rhapsody|Bohemian Rhapsody|波西米亚狂想曲
we-will-rock-you|We Will Rock You|摇滚你
we-are-the-champions|We Are the Champions|我们是冠军
viva-la-vida|Viva la Vida|生命万岁
fix-you|Fix You|修补你
you-belong-with-me|You Belong with Me|
perfect|Perfect|完美
shape-of-you|Shape of You|你的样子
close-to-you|Close to You|靠近你
desperado|Desperado|亡命之徒
all-of-me|All of Me|我的一切
imagine|Imagine|想象
faded|Faded|褪色
bad-day|Bad Day|糟糕的一天
you-raise-me-up|You Raise Me Up|你鼓舞了我
"""

def parse(rows):
    return {name:(label,alias) for name,label,alias in (l.split('|')for l in rows.strip().splitlines())}
names=parse(NAMES);artists=parse(ARTISTS);jp=parse(JAPANESE)
def pronunciation(v):
    han=''.join(re.findall('[一-龥]+',v))
    words=lazy_pinyin(han)
    return ''.join(words)+' '+''.join(w[0] for w in words if w)
def degree(midi,root):
    if midi is None:return '0'
    o,k=divmod(midi-root,12)
    return ('1','#1','2','#2','3','4','#4','5','#5','6','#6','7')[k]+("'"*o if o>0 else ','*(-o))
# A 24-point beat retains both 32nd-note and triplet values.
grid=24
barsize=grid*4
def encode(events,start,root):
    lengths={96:':4',72:':3',48:':2',36:'.',32:':4/3',24:'',18:'/.',16:':2/3',12:'/',9:'//.',8:':1/3',6:'//',4:':1/6',3:'///',2:':1/12',1:':1/24'}
    pos=start%barsize
    out=[]
    for midi,dur in events:
        while dur>0:
            part=min(dur,barsize-pos)
            if part not in lengths:
                if pos%grid:part=min(part,grid-pos%grid)
                part=max(n for n in lengths if n<=part)
            dur-=part
            out.append(degree(midi,root)+lengths[part]+('~' if midi is not None and dur else ''))
            pos+=part
            if pos==barsize:out.append('|');pos=0
    return ' '.join(out)

def titlecase(slug):
    text=unquote(slug).replace('---',' · ').replace('-',' ').replace('_',' ').strip()
    text=' '.join(s if s in ('the','a','of','by','to','for','on','at','in','is','and','an','or','my','with','from')and i>0 else s.capitalize() for i,s in enumerate(text.split()))
    return re.sub(r"\b(Dont|Cant|Doesnt|Didnt|Couldnt|Wont|Wasnt|Isnt|Wouldnt|Shouldnt|Youre|Weve|Ive|Youve|Im|Youll|Ill|Id)\b",lambda m: {'Im':'I’m','Youre':'You’re','Weve':'We’ve','Ive':'I’ve','Youve':'You’ve','Ill':'I’ll','Id':'I’d','Youll':'You’ll'}.get(m[0],m[0][:-1]+'’t'),text)
ranked='let-it-be perfect my-heart-will-go-on take-me-home-country-roads take-me-home---country-roads love-story lemon-tree yesterday hotel-california hey-jude faded someone-like-you i-want-it-that-way my-love shape-of-you fix-you yellow imagine viva-la-vida close-to-you a-whole-new-world cant-help-falling-in-love blue-bird naruto-opening-bluebird zenzenzense nandemonaiya merry-go-round-of-life path-of-the-wind---totoro a-cruel-angels-thesis renai-circulation--bakemonogatari-op4 butter-fly unravel peace-sign---boku-no-hero-academia-op-2 plastic-love kimi-no-shiranai-monogatari sukiyaki say-it loser merry-christmas-mr-lawrence'.split()
def make(record,key,archive=False):
    h=record['hooktheory'];a=h['artist'];s=h['song'];isjp=a in jp
    if key in DUPLICATES or (key in EDITIONS and key not in UPGRADES and not archive):return
    edition=additional(a,s)
    if not edition and not isjp and a not in artists:return
    if s in ('laputa-castle-in-the-sky-main-theme','simple-and-clean','come-back-to-me','sugar-rush') or 'remix' in s:return
    if re.search(r'(^test-|demo|exercise|instrumental-cover|lyricless|backing.track)',s):return
    if edition:artist,extra,title,alias,isjp=edition
    else:
        artist,extra=(jp if isjp else artists)[a]
        title,alias=names.get(s,(titlecase(s),''))
    if key=='JNgqO-QXorz':extra+=' Nicki Minaj 妮琪米娜';alias+=' feat Nicki Minaj'
    if key in CANONICAL:title,alias=CANONICAL[key]
    if a=='avicii' and s=='the-nights-fifa-15-soundtrack':title,alias=CANONICAL['nZgW_YpQgry']
    if a=='one-piece' and s=='we-are':title,alias='ウィーアー！','We Are 海贼王 航海王 ワンピース ONE PIECE'
    if a=='perfume' and s=='spice':title,alias='スパイス','Spice'
    if a=='perfume' and s=='glitter':title='GLITTER'
    if a=='perfume' and s=='cosmic-explorer':title='COSMIC EXPLORER'
    if a=='tatsuro-yamashita' and s=='ride-on-time':title='RIDE ON TIME'
    if not title or len(title)>65:return
    n=record['annotations']
    mel=n.get('melody');har=n.get('harmony')
    if not mel or not har or len(mel)<(9 if isjp else 14)or not n['meters']:return
    if len(n['meters'])>1:return
    meter=n['meters'][0];num=meter['beats_per_bar'];den=meter['beat_unit']
    if num not in (2,3,4,5,6,7,8,9,10,12) or den not in (2,4,8):return
    bpm0=0
    align=record.get('alignment')or{}
    align=align.get('refined')or align.get('user')or{}
    if align.get('beats')and len(align.get('times')or[])>=2:
        bpm0=(align['beats'][-1]-align['beats'][0])*60/(align['times'][-1]-align['times'][0])
    bpm0=bpm0 or 92
    if bpm0*4/den>=178 and den==4 and num in (3,6,12):den=8
    ratio=4/den
    bpm=max(40,min(200,round(bpm0*ratio)))
    tick=lambda v:round(v*ratio*grid)
    notes={}
    for note in mel:
        t=tick(note['onset']);end=tick(note['offset'])
        if end<=t:continue
        m=note['octave']*12+note['pitch_class']
        if t not in notes or notes[t][1]<m:notes[t]=(end,m)
    seq=sorted((t,end,m)for t,(end,m)in notes.items())
    if len(seq)<8 or seq[-1][1]-seq[0][0]<grid*3:return
    pitches=[e[2]for e in seq]
    if len(set(pitches))<3:return
    trans=[k for k in range(0,145,12)if min(pitches)+k>=60 and max(pitches)+k<=97]
    if not trans:return
    shift=min(trans,key=lambda k:abs(median(pitches)+k-73))
    keyInfo=(n['keys'] or [{}])[0]
    root=keyInfo.get('tonic_pitch_class') or 0
    if keyInfo.get('scale_degree_intervals',[2,2])[:2]==[2,1]:root=(root+3)%12
    root=min((60+root,72+root),key=lambda v:abs(v+3-median(pitches)-shift))
    start=seq[0][0];finish=seq[-1][1]
    events=[]
    for i,(t,end,m) in enumerate(seq):
        nextS=seq[i+1][0] if i+1<len(seq) else end
        end=min(end,nextS)
        if nextS-end<2:end=nextS
        events.append((m+shift,end-t))
        if end<nextS:events.append((None,nextS-end))
    global barsize
    barsize=round(grid*num*ratio)
    # In Someone Like You the chorus starts 18 beats after the first clip.
    # Group the first two beats as an upbeat, retaining the chorus bar lines.
    phase=2*grid if key=='ZbgOal_MonY' and not archive else 0
    src=encode(events,start+phase,root)
    ch=[]
    for chord in har:
        t=max(tick(chord['onset']),start);end=min(tick(chord['offset']),finish)
        r=chord.get('root_pitch_class')
        if end<=t or r is None:continue
        offsets=[0]+list(accumulate(chord['root_position_intervals']or[4,3]))
        tones=list(dict.fromkeys((r+p)%12 for p in offsets))
        inv=chord.get('inversion')or 0
        ch.append([(t-start)/24,(end-t)/24,r,tones[inv%len(tones)],tones])
    if not ch:return
    if ch[0][0]>.03 and ch[0][0]<2:
        ch[0][1]+=ch[0][0];ch[0][0]=0
    artistTags=' '.join([a.replace('-',' '),extra,pronunciation(artist)]).strip()
    tags=[s.replace('-',' '),alias,artistTags,pronunciation(title)]
    if isjp:tags.append('日本 日文 日语 JPOP J-POP')
    else:tags.append('英语 英文 欧美')
    namestr=' '.join(tags)
    who='、'.join(h.get('annotators') or ['Hooktheory'])
    source='Sheet Sage / Hooktheory · '+who+' · https://hookpad.hooktheory.com/?idOfSong='+key+' 。取一个旋律选段与和弦，移八度适配口琴，按选段重新配奏。CC BY-NC-SA 3.0。'
    art=['sun','moon','flower','lake','road'][sum(map(ord,s))%5]
    genre='影视' if a in ('joe-hisaishi','disney','yoko-takahashi','radwimps','kouji-wada','kana-boon','kalafina','shiro-sagisu') or s in ('my-heart-will-go-on','blue-bird','unravel','renai-circulation--bakemonogatari-op4')else '流行'
    item=dict(id='hook-'+key,name=title,author=artist,lang='日语'if isjp else'英语',root=root,bpm=bpm,meter=str(num)+'/'+str(den),src=src,changes=ch,art=art,source=source,artistTags=artistTags,aliases=namestr,pickup=bool((start+phase)%barsize),edition='旋律选段',category=genre)
    merit=(len(seq)**.75+len(set(pitches))*.85)*min(1,(finish-start)/grid/14)
    order=ranked.index(s) if s in ranked else 50
    return item,merit,order
selected={};bad=[]
for key,record in records.items():
    try:
        v=make(record,key)
        if not v:continue
        row,merit,order=v
        signature=(row['name'].lower().replace(' ',''),row['author'])
        if signature not in selected or selected[signature][1]<merit:selected[signature]=v
    except Exception as e:bad.append((key,str(e)))
rows=[e[0]for e in sorted(selected.values(),key=lambda v:(v[2],-v[1]))]
if 'sections' in sys.argv:
    from build_world_timing import world
    rows=list(world().values())
    archive=json.loads((tmp/'world-editions.json').read_text('utf8'))
    archive.update({key:make(records[key],key,True)[0] for key in UPGRADES})
else:
    archive={key:make(records[key],key,True)[0] for key in EDITIONS}
for old,(new,scale,start) in UPGRADES.items():
    index=next(i for i,row in enumerate(rows) if row['id'][5:] in (old,new))
    first,last,_=PAIRS[new]
    item=make(joined(new,records),new)[0]
    assert item['name']==archive[old]['name'] and item['author']==archive[old]['author']
    item['source']=item['source'].split(' · https://')[0]+' · '+ ' 、'.join(
        records[k]['hooktheory']['urls']['clip'] for k in (first,last))+' 。按同一录音的相邻拍点连接两段旋律和和弦，移八度适配口琴。CC BY-NC-SA 3.0。'
    if new=='ZbgOal_MonY':item['source']+='为对齐副歌小节，开头两拍排作弱起。'
    rows[index]=item
assert len({r['id'] for r in rows})==len(rows)==1488
assert all(any(song['id']=='hook-'+to for song in rows) for to,_,_ in EDITIONS.values())
(tmp/'world-editions.json').write_text(json.dumps(archive,ensure_ascii=False),encoding='utf8')
print('Rejected malformed:',len(bad),bad[:6])
print('Entries',len(rows),'languages',Counter(s['lang']for s in rows),'artists',len(set(s['author']for s in rows)))
print('EN',[(s['name'],s['author'])for s in rows if s['lang']=='英语'][:19])
print('JP',[(s['name'],s['author'])for s in rows if s['lang']=='日语'][:34])
for title in ['Let It Be','My Heart Will Go On','Perfect','ブルーバード','前前前世','恋愛サーキュレーション','人生のメリーゴーランド']:
    for x in rows:
        if x['name']==title:print(title,x['author'],x['bpm'],x['meter'],len(x['src'].split()),x['src'][:45])
dest=ROOT/'assets/world.js'
dest.write_text('/* Lead sheet excerpts derived from Sheet Sage / Hooktheory, CC BY-NC-SA 3.0. See SOURCES.md for attribution. */\nwindow.Wind.worldSongs='+json.dumps(rows,ensure_ascii=False,separators=(',',':'))+';\n',encoding='utf8')
print(dest.name,dest.stat().st_size)
