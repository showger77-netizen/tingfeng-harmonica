"""Additional Sheet Sage titles, resolved artist names and multilingual aliases."""
from joined_sections import UPGRADES
# Reversed artist/title and duplicate chorus entries retain redirects in collections.js.
DUPLICATES={'RzojwBbjmDe','ROmNzXQQmNw','_QLgnJ_Pg-V'}
# Beat coordinates on the retained edition are start + scale * oldBeat.
# The shorter excerpts of The Nights and Joanne start at the second phrase.
EDITIONS={
 **UPGRADES,
 'KexEQdMKx_B': ('d_gw-RkeoGV',4/3,0),
 'ROmNAbl_oNw': ('nZgW_YpQgry',1,0),
 'KexEbyJLo_B': ('nZgW_YpQgry',1,32),
 'nJmBkVJkgAV': ('Dpgv_Lykxad',1,0),
 'nJmBKlLbgAV': ('nvgyAXbXgkA',2,32),
}
CANONICAL={
 'nZgW_YpQgry':('The Nights','FIFA 15 Soundtrack Father Told Me'),
 'Dpgv_Lykxad':('Catch My Breath','Catching My Breath'),
 'd_gw-RkeoGV':('Believer','Believer Alternate Version'),
 'nvgyAXbXgkA':('Joanne','Where Do You Think You’re Goin'),
}
JP={
 'yoko-hikasa':('日笠阳子','日笠陽子 Yoko Hikasa',{'utsukushiki-zankoku-na-sekai':('美しき残酷な世界','进击的巨人 進撃の巨人 美丽而残酷的世界')}),
 'naruto':('增田俊郎','増田俊郎 Toshiro Masuda MUSASHI PROJECT',{'sadness-and-sorrow':('哀と悲','Sadness and Sorrow 火影忍者 Naruto')}),
 'nijigasaki-high-school-idol-club':('虹咲学园学园偶像同好会','虹ヶ咲学園スクールアイドル同好会 Love Live 虹咲', {
  'love-live---love-u-my-friends':('Love U my friends',''),
  'love-live---mirai-harmony':('未来ハーモニー','Mirai Harmony 未来和声')}),
 'hoshino-gen':('星野源','Gen Hoshino Hoshino Gen ほしのげん',{'koi':('恋','逃避虽可耻但有用 逃げ恥 恋舞')}),
 'ai-otsuka':('大塚爱','大塚愛 Otsuka Ai Ai Otsuka',{'planetarium':('プラネタリウム','星象仪 星象儀 花样男子 花より男子')}),
 'haruka-tomatsu':('户松遥','戸松遥 Haruka Tomatsu',{'yume-sekai---sword-art-online-ed1':('ユメセカイ','梦世界 刀剑神域 SAO')}),
 'yoshiki-feat-hyde':('YOSHIKI feat. HYDE','林佳树 林佳樹',{'red-swan':('Red Swan','红天鹅 进击的巨人 進撃の巨人')}),
 'yoko-ando':('安藤裕子','Yuko Ando 安藤裕子',{'shock':('衝撃','冲击 Shogeki 进击的巨人 進撃の巨人')}),
 'fripside':('fripSide','南条爱乃 南條愛乃 某科学的超电磁炮 とある科学の超電磁砲',{
  'only-my-railgun':('only my railgun','我的电磁炮 炮姐'),
  'level5--judgelight---to-aru-kagaku-no-railgun-op2':('LEVEL5 -judgelight-','科学超电磁炮')}),
 'claris':('ClariS','克拉丽丝',{
  'connect':('コネクト','Connect 连接 魔法少女小圆 魔法少女まどか☆マギカ'),
  'click':('CLICK','伪恋 ニセコイ'), 'hitorigoto':('ヒトリゴト','自言自语 埃罗芒阿老师 エロマンガ先生')}),
 'kyary-pamyu-pamyu':('きゃりーぱみゅぱみゅ','卡莉怪妞 凯莉葩缪葩缪 Kyary Pamyu Pamyu',{
  'candy-candy':('CANDY CANDY','糖果'), 'do-do-pi-do':('do do pi do',''),
  'fashion-monster':('ファッションモンスター','时尚怪兽'),'furisodation':('ふりそでーしょん',''),
  'harajuku-iyahoi':('原宿いやほい','原宿'),'kamaitachi':('かまいたち',''),
  'kimino-mikata':('きみのみかた',''), 'kira-kira-killer':('きらきらキラー',''),
  'mondai-girl':('もんだいガール','问题女孩'),'ninja-re-bang-bang':('にんじゃりばんばん','忍者棒棒'),
  'otona-na-kodomo':('おとななこども',''),'ponponpon':('PONPONPON',''),
  'tsukematsukeru':('つけまつける','戴上假睫毛')}),
 'choucho':('ChouCho','ちょうちょ',{'yasashisa-no-riyuu-hyouka-op':('優しさの理由','温柔的理由 冰菓 氷菓')}),
 'ayaka-hirahara':('平原绫香','平原綾香 Ayaka Hirahara',{'jupiter':('Jupiter','木星')}),
 'yuzu':('柚子','ゆず Yuzu',{'hikare':('ヒカレ','')}),
 'jin':('じん','自然之敌P 自然の敵P Jin 阳炎计划 カゲロウプロジェクト 初音未来 IA',{
  'ayanos-theory-of-happiness':('アヤノの幸福理論','文乃的幸福理论'),
  'children-record':('チルドレンレコード','孩童纪录'),'jinzou-enemy':('人造エネミー','人造敌人'),
  'konohas-state-of-the-world':('コノハの世界事情','九之濑遥的世界事情'),
  'mekakushi-code':('メカクシコード','目隐编码'),'outer-science':('アウターサイエンス','界外科学'),
  'yobanashi-deceive':('夜咄ディセイブ','夜谈欺骗')}),
 'deco-27':('DECO*27','初音未来 初音ミク Hatsune Miku',{'streaming-heart':('ストリーミングハート','Streaming Heart')}),
 'orange-range':('ORANGE RANGE','橘子新乐园',{'asterisk':('＊〜アスタリスク〜','死神 BLEACH')}),
 'flow':('FLOW','',{'cha-la-head-cha-la---dragon-ball-z-opening':('CHA-LA HEAD-CHA-LA','龙珠Z 七龙珠')}),
 'egoist':('EGOIST','chelly',{'departures--anata-ni-okuru-ai-no-uta-':('Departures 〜あなたにおくるアイの歌〜','罪恶王冠 ギルティクラウン')}),
 'fhana':('fhána','fhana 小林家的龙女仆 小林さんちのメイドラゴン',{
  'aozora-no-rhapsody':('青空のラプソディ','青空狂想曲'),
  'rhapsody-of-blue-sky':('青空のラプソディ','青空狂想曲')}),
 'joe-inoue':('井上乔','井上ジョー Joe Inoue',{'closer':('CLOSER','火影忍者疾风传 Naruto')}),
 'junko-yagami':('八神纯子','八神純子 Junko Yagami City Pop',{
  'mizu-iro-no-ame':('みずいろの雨','水色之雨'),'tasogare-no-bay-city':('黄昏のBAY CITY','黄昏的海湾城市')}),
 'hiroko-moriguchi':('森口博子','Hiroko Moriguchi 高达 ガンダム',{
  'eternal-wind--shining-smiles-in-the-wind-':('ETERNAL WIND 〜ほほえみは光る風の中〜','F91'),
  'zeta-gundam---mizu-no-hoshi-e-ai-wo-komete':('水の星へ愛をこめて','水之星 Z高达')}),
 'babymetal':('BABYMETAL','',{'gimme-chocolate':('ギミチョコ!!','给我巧克力')}),
 'yuki':('YUKI','磯谷有希',{'dramatic':('ドラマチック','蜂蜜与四叶草 ハチミツとクローバー')}),
 'nano-ripe':('nano.RIPE','花开伊吕波 花咲くいろは',{
  '15-byou-hanasaku-iroha-cm':('15秒',''),'omokage-warp-hanasaku-iroha-op-2':('面影ワープ','')}),
}
EN={
 'rick-astley':('Rick Astley','瑞克艾斯里 Rickroll 瑞克摇',{'never-gonna-give-you-up':('Never Gonna Give You Up','永不放弃你'),'together-forever':('Together Forever','')}),
 'shakira':('Shakira','夏奇拉 夏琪拉',{'try-everything':('Try Everything','疯狂动物城 Zootopia'),'waka-waka':('Waka Waka','This Time for Africa 南非世界杯'),'whenever-wherever':('Whenever, Wherever',''),'hips-dont-lie-ft-wyclef-jean':('Hips Don’t Lie','Wyclef Jean')}),
 'james-arthur':('James Arthur','詹姆斯亚瑟',{'say-you-wont-let-go':('Say You Won’t Let Go','')}),
 'joji':('Joji','乔治米勒 George Miller',{'slow-dancing-in-the-dark':('SLOW DANCING IN THE DARK','暗夜慢舞'),'gimme-love':('Gimme Love',''),'cant-get-over-you':('CAN’T GET OVER YOU','')}),
 'm2m':('M2M','窈窕美眉 魔力双姝',{'dont-say-you-love-me':('Don’t Say You Love Me','宝可梦 Pokémon')}),
 'maroon-5-ft-sza':('Maroon 5','魔力红 SZA',{'what-lovers-do':('What Lovers Do','SZA')}),
 'scorpions':('Scorpions','蝎子乐队',{'wind-of-change':('Wind of Change','变革之风'),'rock-you-like-a-hurricane':('Rock You Like a Hurricane','')}),
 'sting':('Sting','斯汀',{'fields-of-gold':('Fields of Gold','金色麦田'),'shape-of-my-heart':('Shape of My Heart','这个杀手不太冷 Léon'),'desert-rose':('Desert Rose','Cheb Mami 沙漠玫瑰')}),
 'natalie-imbruglia':('Natalie Imbruglia','娜塔莉安博莉亚',{'torn':('Torn','')}),
 'take-that':('Take That','接招合唱团',{'back-for-good':('Back for Good',''),'shine':('Shine',''),'never-forget':('Never Forget','')}),
 'vance-joy':('Vance Joy','万斯乔伊',{'riptide':('Riptide','激流'),'georgia':('Georgia','')}),
 'owl-city-featuring-carly-rae-jepsen':('Owl City','猫头鹰之城 Carly Rae Jepsen 卡莉蕾吉普森',{'good-time':('Good Time','Carly Rae Jepsen 好时光')}),
 'alicia-keys':('Alicia Keys','艾丽西亚凯斯 艾莉西亚凯斯',{'girl-on-fire':('Girl on Fire',''),'no-one':('No One',''),'we-are-here':('We Are Here','')}),
 'olivia-rodrigo':('Olivia Rodrigo','奥利维亚罗德里戈',{'drivers-license':('drivers license','驾照'),'good-4-u':('good 4 u',''),'brutal':('brutal','')}),
 'lauv':('Lauv','Ari Leff 阿里莱夫',{'breathe':('Breathe',''),'comfortable':('Comfortable','')}),
 'phil-collins':('Phil Collins','菲尔柯林斯',{'in-the-air-tonight':('In the Air Tonight',''),'youll-be-in-my-heart':('You’ll Be in My Heart','人猿泰山 Tarzan 你在我心里面')}),
 'creedence-clearwater-revival':('Creedence Clearwater Revival','CCR 信条清水复兴合唱团',{'have-you-ever-seen-the-rain':('Have You Ever Seen the Rain','你可曾见过雨'),'bad-moon-rising':('Bad Moon Rising',''),'proud-mary':('Proud Mary','')}),
 'the-black-eyed-peas':('The Black Eyed Peas','黑眼豆豆',{'i-gotta-feeling':('I Gotta Feeling','')}),
 'america':('America','美国乐队',{'a-horse-with-no-name':('A Horse with No Name','无名之马')}),
 'a-ha':('a-ha','Aha 挪威乐队',{'take-on-me':('Take On Me',''), 'the-sun-always-shines-on-tv':('The Sun Always Shines on T.V.','')}),
 'the-fray':('The Fray','冲突乐队',{
  'how-to-save-a-life':('How to Save a Life','实习医生格蕾'), 'never-say-never':('Never Say Never',''),
  'over-my-head---cable-car':('Over My Head (Cable Car)',''), 'you-found-me':('You Found Me','')}),
 'kansas':('Kansas','堪萨斯乐队',{'dust-in-the-wind':('Dust in the Wind','风中之尘'),
  'carry-on-my-wayward-son':('Carry On Wayward Son','邪恶力量'),'carry-on-wayward-son':('Carry On Wayward Son','邪恶力量')}),
 'anastasia':('Liz Callaway','安娜斯塔西娅 Anastasia',{'once-upon-a-december':('Once Upon a December','真假公主 十二月往事')}),
 'spice-girls':('Spice Girls','辣妹组合 辣妹合唱团',{'wannabe':('Wannabe',''),'2-become-1':('2 Become 1',''),
  'stop':('Stop',''),'mama':('Mama',''),'viva-forever':('Viva Forever','')}),
}
def additional(artist,slug):
    if artist=='sailor-moon' and slug in ('moonlight-densetsu','heart-moving'):
        a,t=('DALI','ムーンライト伝説') if slug=='moonlight-densetsu' else ('高松美砂絵','HEART MOVING')
        return a,'美少女战士 美少女戦士セーラームーン 月光传说',t,'Sailor Moon',True
    rec=JP.get(artist) or EN.get(artist)
    if rec and slug in rec[2]:
        return rec[0],rec[1],*rec[2][slug],artist in JP
