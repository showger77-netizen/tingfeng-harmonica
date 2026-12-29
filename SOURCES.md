# 听风口琴的曲谱、音源与许可

本项目原创代码采用 PolyForm Noncommercial 1.0.0，仅供个人口琴练习与非商业技术交流，严禁任何商业用途。曲谱包括单声部改编、按谱手录和自动转写。资料库、程序和音色的许可各自适用；原词曲著作权归原权利人所有。公开发布、分发或使用具体歌曲及改编谱前，需要另行确认原作品的授权。

## 使用者提供的谱面

《天空之城》《永远常在》《Free Loop》依据使用者提供的三张蓝调口琴网谱图整理。记录单旋律、时值、反复结构和谱上标注的和弦。前两张未标速度。原图文件没有嵌入网页。

| 练习谱 | 1× 参考和换算 |
|---|---|
| 天空之城 | 久石让为[宫崎骏电影《天空之城》](https://www.ghibli.jp/works/laputa/)创作的片头配乐[《从天而降的少女》](https://music.apple.com/us/album/the-girl-who-fell-from-the-sky/882407903?i=882407916)约 2 分 28 秒。[SongBPM](https://songbpm.com/%40joe-hisaishi/the-girl-who-fell-from-the-sky) 标为 116 BPM，作为照片谱的练习参考。主谱 43 小节，含弱起共 173 拍，约 89.48 秒。三拍练习前奏另计。未与原声逐拍对齐。 |
| 永远常在 | 参考[木村弓原唱的乐句时间](https://www.lyricdown.com/lrc/always-with-me-1943490)。以 5.46 秒为第一句起点，后续标记为 17.07、29.56、40.37 和 53.87 秒。显示基准 126 BPM，播放按分段时间换算。 |
| Free Loop | 参考 [Daniel Powter 录音](https://www.beatport.com/track/free-loop/25654436)、[SongBPM](https://songbpm.com/%40daniel-powter/free-loop) 和[主歌时间](https://www.lyricdown.com/lrc/daniel-powter-daniel-powter-dp-free-loop-22470817)。谱面每两个四分拍对应录音主拍，1× 取 151 BPM，原图标 130。按一、二房反复。 |

《天空之城》只显示一份练习谱。原图第 13、38 小节各计 4.5 拍，练习谱保留第 4 孔吸气的两拍连音，末音改为半拍。第 1、3、5、17、26、28、30 小节的部分提前进入调整到下一拍，保留实际起音的音高顺序。原图时值仅用于旧练习位置迁移和识谱核对。

## 本地曲谱

首页 36 首由本地曲库按熟悉度、旋律可辨性和现有资料的完整度手选。华语 18 首、英语 10 首、日语与日本配乐 8 首。顺序见 [collections.js](collections.js)，未接入实时热度榜。语种按钮只筛选这一页。从精选开始输入时，[本地搜索](song-search.js) 使用全库的歌名、歌手和别名，在空闲时建立检索索引。

### 华语主旋律及伴奏

Wave A 在原有 207 首 POP909 主旋律上增加 58 首，Wave C 再增 90 首，合计 355 首。清单末六行是本轮新增编号。《初爱》去掉源标题的「【原版】」，保留编号 203。按歌手、曲名、演唱版本和曲库覆盖筛选。蔡依林《Love Love Love》的[发行资料](https://music-tw.line.me/track/1026836009)标有原曲《Stop Stop Stop》，本轮未收入。用本机归档 `tests/results/before-full/` 和 `pop-source.zip` 运行 `python tests/build_curated_pop.py`，同步生成旋律、时钟、钢琴和间奏。

- [Music X Lab 的 POP909](https://github.com/music-x-lab/POP909-Dataset) 收录 909 首。本地按[选曲清单](tests/pop-selection.txt)收录主旋律与伴奏。原库附 [MIT 许可](assets/POP909-LICENSE.txt)。从 MELODY 及 PIANO 声部提取旋律及钢琴伴奏，使用录音拍点与 MIDI 时钟。保留速度变化，去除首尾空拍，按需要整体移调以适应 12 孔音域。用录音分句及发音时值修正部分断音，保留正常换气，伴奏跟随主谱时钟。详见 [build_curated_pop.py](tests/build_curated_pop.py) 与 [vocal_lines.py](tests/vocal_lines.py)。
- 另有 5 首周杰伦作品来自 wfz2006 的[钢琴改编谱](https://github.com/wfz2006/piano-scores/tree/fc29a1b3077d96dd9dd30799a00535a69081f2cf)及[八音盒改编谱](https://github.com/wfz2006/jaychou-musicbox-scores/tree/76cbfddf93d8416498266564c67412daa33fc757)。供个人学习。钢琴谱取右手旋律并保留伴奏声部。八音盒谱取旋律轨，按编配缩短到二分之一或四分之一时值。同起点多音保留高音。《稻香》略去引子重复长音，《等你下课》下移三个半音。详见 tests/build_jay.py 和 tests/build_backing.py。

间奏利用 POP909 的 BRIDGE 声部与 chord_midi 和弦记录，在旋律休止期间衔接钢琴。逐音力度来自旋律轨中有力度变化的 MIDI 起音。音符、和弦、力度与移调的对齐方式见 [build_interludes.py](tests/build_interludes.py)。

周杰伦改编谱按编配时值换算。具体参考链接见 [timing.js](timing.js) 及曲目速度面板。其余热门主旋律的来源和处理见下文。

> Ziyu Wang, Ke Chen, Junyan Jiang, Yiyi Zhang, Maoran Xu, Shuqi Dai, Guxian Bin and Gus Xia. [POP909: A Pop-song Dataset for Music Arrangement Generation](https://arxiv.org/abs/2008.07142). Proceedings of the 21st International Society for Music Information Retrieval Conference, 2020.

### 中、英、日主旋律改编

曲谱按整份可用的主旋律整理，不靠循环副歌拼成长曲。不同发行版本、过门、和声、说唱和尾奏可能与指定录音不同。保留每首歌的来源、时钟类型和必要的改编说明。旧版的 Hooktheory 片段已从内置曲库移除。

- 《一路向北》《告白气球》《好久不见》《后来》等参考 [Flame-shi 收录的简谱](https://github.com/Flame-shi/musical-notation) 及谱面署名，按反复、间奏和尾句整理。详见 [lead_sheets.py](tests/lead_sheets.py) 和 [mandarin_editions.py](tests/mandarin_editions.py)。
- 《孤勇者》《富士山下》《最佳损友》等使用 [SongComposer](https://huggingface.co/datasets/Mar2Ding/songcompose_data) 的配对旋律。参照 [LRCLIB](https://lrclib.net/) 的录音分句或 [AMLL TTML DB](https://github.com/amll-dev/amll-ttml-db) 的逐字时间核对乐段。网页保留数值时标，不附歌词和原唱。繁简归一使用 [OpenCC](https://github.com/BYVoid/OpenCC) 字典。详见 [anchored_melody.py](tests/anchored_melody.py) 和[华语校时说明](tests/mandarin-sources.md)。
- 生物股长《ブルーバード》（青鸟）依照[蓝调口琴网五线谱](https://github.com/xks19943/notation/blob/a91b5309ee88cca57bf165c171532df02b5d3d97/harmonica/329-《青鸟--from%20火影忍者》.png)重录，按 C 调半音阶口琴重新计算吹吸和按键，展开反复与不同结尾。按单曲版乐句的时间核对 152 BPM，八小节器乐间奏补配和弦。原图声明未经许可请勿用作商业用途，仅供个人非商业练习。
- 《七里香》《青花瓷》《起风了》和部分日语歌参考 [Harmonica Deck](https://github.com/JikoSchnee/delta-harmonica-macro) 的社区改编。Required Notice: Copyright (c) 2026 JikoSchnee. [PolyForm Noncommercial 1.0.0](assets/Harmonica-Deck-LICENSE.txt)。发布者名见各谱来源栏。《千本桜》《雪の華》等按相邻音的间隔区分二等分和三等分。《前前前世》逐个修正原文件小数截断造成的分拍偏差，保留谱面速度。
- 英语歌曲取自 Madeline Hamilton 等人的 [BiMMuDa](https://github.com/madelinehamilton/BiMMuDa)、David Temperley 与 Trevor de Clercq 的 [Rolling Stone 200](https://rockcorpus.midside.com/melodic_transcriptions.html) 和 Colin Raffel 的 [Lakh MIDI Dataset](https://colinraffel.com/projects/lmd/)（[CC BY 4.0](assets/Lakh-LICENSE.txt)，[MIDI 文件索引](https://github.com/ryohey/lakh-midi)）。取单一旋律轨并转写，按资料保留拍点、和弦或速度事件。详见 [build_full_world.py](tests/build_full_world.py)。

Wave A 另收 15 份 [Harmonica Deck 固定版本](https://github.com/JikoSchnee/delta-harmonica-macro/tree/4ee62070cc4fb7b7ca8ae03b3a156e5e1b67bb04)的全曲改编。使用本机 `delta-index.json` 对应的 0、3、14、15、20、22、23、24、26、28、33、43、47、49、56 号文件，署名与文件链接分别保留在曲谱来源和速度资料中，适用上面的 PolyForm Noncommercial 许可。运行 `python tests/build_full_world.py` 时，`extra_deck()` 在原有版本之后读取这些谱，排除重复的《夜曲》《龙卷风》和时长不足 90 秒的《恋爱循环》。密集起音相距不足 80 毫秒时取高音，保留该组的起止时间。此处理仅用于新增改编。

Wave C 新增 29 首 BiMMuDa 年榜旋律和 6 首 Lakh 编配。BiMMuDa 使用本地归档 `d9b2222f723432ab1b6474cf059d9c9c1e1f73fe` 中的完整 MIDI。Lakh 使用 `d8f63a9e15551e038e09117c0a263214ea6cf8d1`，按本地索引 lm-33、75、102、139、217、621 选择声部。声部按应用解析后的通道排序，逐份核对旋律音符数。筛选要求为 20–240 BPM、超过 90 秒且超过 100 次起音。

歌手栏对应收录版本。Ray Charles、Carpenters、Roberta Flack、Whitney Houston、Céline Dion 的五份翻唱谱在来源中分别列出 Don Gibson、Richard Chamberlain、Lori Lieberman、Dolly Parton、Jennifer Rush 的原唱信息。《Hello, Dolly!》区分音乐剧首演和录音版本。华语旧谱中《月亮代表我的心》《月半小夜曲》《但愿人长久》等也补充了早期版本说明。[署名表](tests/results/wave-c-credits.json)逐项列出曲名、演唱者或作曲者及谱源。资料核对以现有谱源、任务提供的选曲资料与本地索引为限，不能据此认定每份改编都对应首发录音。

### 入门与练习

[练习曲册](easybook.js) 增加 11 首古典主题和 9 首民歌、传统曲调及历史歌曲。独奏练习版取主声部，按 12 孔音域移调，简化装饰音、反复和伴奏，速度供练习使用。古典主题归入「其他」。

- 《茉莉花》《康定情歌》取本地 jianpu-db 的 `茉莉花_3`、`康定情歌_2`，按乐句重排拍值和八度。《丹尼男孩》取爱尔兰传统曲调 Londonderry Air（George Petrie《The Ancient Music of Ireland》，1855），参考本地 `伦敦德里小调`。
- 《红河谷》《苏珊娜》《绿袖子》《斯卡布罗集市》沿用归档 `before-full/easybook.js` 的单声部练习材料。《苏珊娜》按 2/4 重新划拍。《甜蜜的家》取下列 Bishop 1823 年谱的第一段。《梦见家和母亲》取 [J. P. Ordway 1868 年版，Levy 100.068](https://levysheetmusic.mse.jhu.edu/collection/100/068)。
- 《卡农》取帕赫贝尔 D 大调卡农的低音进行与第一小提琴主题（[柏林国立图书馆藏抄本 Mus.ms. 16481/8，约 1838–1842 年](https://imslp.org/wiki/Canon_and_Gigue_in_D_%28Pachelbel%2C_Johann%29)）。《致爱丽丝》取 [Nohl 1867 年初版](https://imslp.org/wiki/Fur_elise)开头。《欢乐颂》取贝多芬第九交响曲末乐章主题（Schott，1826）。
- 《蓝色多瑙河》取[施特劳斯钢琴版第一圆舞曲，Spina 版号 19216](https://s9.imslp.org/files/imglnks/usimg/0/09/IMSLP311227-PMLP06843-Strauss,_Johann_Sohn-Op_314_Spina_19216.pdf#page=3)。《梦幻曲》取[舒曼《童年情景》第七首，Breitkopf & Härtel 1880 年版](https://s9.imslp.org/files/imglnks/usimg/c/cb/IMSLP289791-PMLP02799-Schumann,_Robert_Werke_Breitkopf_Gregg_Serie_7_Band_3_RS_53_Op_15_scan.pdf#page=5)。《乘着歌声的翅膀》取[门德尔松 Op.34 No.2，Breitkopf & Härtel 版号 5783](https://s9.imslp.org/files/imglnks/usimg/9/92/IMSLP771941-PMLP22671-Mk90-Nachtr_47.pdf)的声乐主题。
- 《天鹅湖》第二幕情景、《念故乡》（德沃夏克第九交响曲第二乐章）、勃拉姆斯《摇篮曲》Op.49 No.4、《G大调小步舞曲》（1725 年《安娜·玛格达莱娜·巴赫笔记本》所载佩措尔德作品）和《土耳其进行曲》（莫扎特 K.331 第三乐章）使用本机曲册归档的主题练习谱。

保留常见童谣、传统曲调和少量民歌，方便练习单音、换气和弱起。四组音阶与换气练习依据 C 调 12 孔 Solo 排列编写。部分练习曲使用自编钢琴和弦。其余从单旋律推测和弦的曲目会在播放器中提示。

## 在线选谱

「公版与传统器乐」内的三份离线 ABC 由下列历史印本的单旋律声部转写。均在 1900 年前刊印，距今超过 95 年，原作与历史编者的保护期已届满。仅取公有领域谱面，不使用现代编曲、歌词、伴奏或录音。ABC 的 Q 为练习速度，导入时不展开装饰音与歌词反复。

- **Auld Lang Syne（友谊地久天长）**。Robert Burns 采集整理，James Johnson 编，爱丁堡，1796 年《The Scots Musical Museum》第五卷第 413 首，[第 426 页原谱](https://deriv.nls.uk/dcn23/8780/87802620.23.pdf#page=29)。采用该版 D 大调旧调，含主段与副歌，与后世常唱曲调不同。
- **Home! Sweet Home!（甜蜜的家）**。Henry Rowley Bishop 作曲，谱首注明部分取材于西西里曲调。伦敦 Goulding, D’Almaine, Potter & Co. 刊《Clari, or the Maid of Milan》，[首刊书目约 1823 年](https://catalogue.nli.ie/Record/vtls000366738)，[伦敦印谱第 27–29 页](https://s9.imslp.org/files/imglnks/usimg/e/e6/IMSLP399164-PMLP489152-clariormaidofmil00bish_1.pdf#page=29)。取 Clari 的 E 大调声部，保留两段唱腔差别与中间休止，省去钢琴引子、尾奏和自由花饰。
- **Greensleeves（绿袖子）**。英格兰传统曲调，William Chappell 编，伦敦《Popular Music of the Olden Time》[1859 年刊本第一卷书目](https://books.google.com/books/about/Popular_Music_of_the_Olden_Time.html?id=8j3aAAAAMAAJ)，[第 230 页「Tune of Green Sleeves. Oldest Copy」](https://deriv.nls.uk/dcn23/9469/94695527.23.pdf#page=278)。取旧版副段，保留 6/8 拍。原旋律最低 B3，为适配 C 调 12 孔口琴整体升高八度。

普通搜索使用 519 个内置条目（含 4 组基础练习）和「我的」。顶栏「淘谱广场」另列 **4,351 份离线秒开参考谱**，其中 1,351 份为 MIDI 转写缓存，3,000 份为简谱原稿。合计 4,870 份，按谱稿计，同曲可有多版。空框可按六类翻页，点击「试吹」临时练习，点曲名可校对、试听和切换简谱版本。分类依据本地曲名、署名、来源及关键词，允许交叉收录。排序参考 [Spotify 地区榜存档](https://kworb.net/spotify/)、[Apple Music 排行榜](https://music.apple.com/) 和人工别名表。自动转写检查音域、时钟与可读性，旋律、节奏和完整度仍需核对。

- 扩展搜索输入时只查本机。点击「联网补搜歌名」，或主动提交非空搜索且本地两栏均无谱时，先查 [MusicBrainz](https://musicbrainz.org/doc/MusicBrainz_API)。失败或没有有效匹配时查 [LRCLIB](https://lrclib.net/docs) 的 `/api/search?q=…`，仍无结果才分地区查 [Apple Search](https://itunes.apple.com/search)。每次请求限时 3.6 秒。浏览器通过 CORS 请求 JSON，不带凭据和来源页信息，不加载外部脚本。LRCLIB 仅映射记录编号、曲名、歌手、专辑和时长，不取用或缓存歌词字段。返回资料可预填导入表单，不能当作乐谱。
- 谱稿缺失或主动「从源站重读」时按固定修订号访问 GitHub Raw、Fastly jsDelivr、Gcore jsDelivr。简谱每隔 900 毫秒加开下一源，遇到网络错误或服务异常立即补位，最先读完后中止其余请求。MIDI 按顺序回退。两者每源限时 4.2 秒，遇到 404、内容不符或解析错误即停止。900 毫秒是启动镜像的间隔，实际等待取决于网络。

- [Francium-223/jianpu-db](https://github.com/Francium-223/jianpu-db/tree/927def61f3dcae7cbeb54e7ca7777205e4b76fc4) 版本 `927def61f3dcae7cbeb54e7ca7777205e4b76fc4`。索引含 38,399 个标题、51,987 份候选谱稿的文件名、作者等元数据和拼音。上述 3,000 份简谱保留原稿出处、署名和状态。[构建脚本](tests/build_cached_drafts.py)从同一归档重读[前版清单](tests/drafts-wave-a.txt)，另选 1,500 个不同的规范化标题。按影视、古典民歌、怀旧和欧美等主题补足覆盖，全部通过应用的简谱解析及计时时钟检查。首次浏览广场或检索时在本机解压，命中后可断网预览。八度修正为算法建议。
- 索引由 [build_search.py](tests/build_search.py) 生成。更新曲库后运行 [build_cached_drafts.py](tests/build_cached_drafts.py)，校验本地 ZIP 与索引版本，按 70 至 750 音、等级 0 或 1 筛选。优先常搜曲、口琴曲和应用实际打开的版本，其余兼顾热度、署名与压缩大小。逐份用网页解析器和时钟校验后写入 `assets/cached-drafts.js`。同一曲名可有多份谱稿，谱稿数不计入内置曲库总数。
- [The Session](https://thesession.org/) 提供联网民谣搜索。用户选择查询后向该站发送搜索词，导入时按 ABC 记录的谱面顺序解析，保留版本与原网址。反复和装饰音需要核对。

## 音色

- 两组实录口琴分别采自 Simone Piervergili 的 [Lee Oskar](https://github.com/NeoSoundFonts/SimonePiervergili-LeeOskar/tree/6a6f36088c99d4018c86c4c5496f97bceff4ee53) 和 [Hohner Silverstar](https://github.com/NeoSoundFonts/SimonePiervergili-HohnerSilverstar/tree/84f2be6855bc066ada5fbfd56eacede5bcc65cc8)，均采用 [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)，各取 10 个单音。录音来自全音阶口琴，演奏时按半音阶音高移调。网站的按键吹吸、音域及指法按 C 调 12 孔 Solo 排列计算。
- [Salamander Grand Piano](https://github.com/Tonejs/audio/tree/master/salamander)，Alexander Holm 录制，由 Tone.js 分发，采用 [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)。取 20 个钢琴 MP3 采样。
- [FluidR3 GM](https://github.com/gleitz/midi-js-soundfonts)，Frank Wen 制作，MIDI.js Soundfonts 转为 MP3，采用 [CC BY 3.0 US](https://creativecommons.org/licenses/by/3.0/us/)。弦乐、尼龙弦吉他和原声贝司分别取 11、13、9 个采样。
- [build_acoustic.py](tests/build_acoustic.py) 对采样进行重采样、滤波、起音裁切、音量测量和调音，长音采用相关性匹配及交叉淡化循环。页面离线加载 24 kHz PCM。轻打击乐和小房间混响由程序生成。各曲目依据速度、拍号、旋律、现有和弦与伴奏材料配器，演奏中没有使用原唱录音。

[voice_reeds.py](tests/voice_reeds.py) 测量口琴单音稳定部分的泛音，参考相邻采样轻微调整各次泛音的相对强度，并校正持续段音量。保留原起音、气息变化和采样音高。可用 [reed_scale.py](tests/reed_scale.py) 检查跨采样边界的音量、音准与音色连续性。

[自动编配](ensemble.js)用每份谱的基准速度决定主谱伴奏密度。切换练习速度时，原有各音按同一时间轴伸缩。快速 3/4 与 3/8 练习谱中，每分钟写有至少 156 个单位拍时，自动配的吉他与打击乐以整小节为大拍。这个阈值服务于练习编配，不用于判断录音速度。《Perfect》现用的 6/8 拍改编谱按四分音符计为 95 BPM。

对照本地来源后，将《Hey Jude》第 27、48 小节和《The Sound of Silence》第 7、13、23、29、45、55 小节按 2/4 拍标示。校正这八处的拍号、节拍器和伴奏重音，主旋律起音与和弦切换时刻不变。详见[短小节核对](tests/short_measures.py)和[变拍前后比较](tests/meter_audit.js)。

## 本机录音与旋律检索

[audio.js](audio.js) 从选定的录音提取一条旋律并保留起音时间。[melody-search.js](melody-search.js) 用连续五个音的四个音程查找候选，同时考虑同音重复、八度与移调。[match-tempo.js](match-tempo.js) 再检查音高、起音间隔、覆盖比例和前后段的速度一致性。候选过于接近时不推荐曲目。该过程不读取文件名作为比对证据，也不会联网查询这段录音。

独奏模式按局部音量跟踪音高，每 5 毫秒查看一次气流强度变化，利用音高走势区分颤音、吐音和真正的半音变化。带伴奏模式综合模型置信度、各候选音的基频与泛音能量、附近的主旋律音区和多个声部同时发声的情况。短时音量另与前后约 6 秒内的音量比较，以减少把伴奏过门记成旋律的情况。识别器有时仍会漏掉很轻的音或多记和弦中的音。

分析前先检查左右声道是否相互抵消。信号偏小时，整段使用相同的增益。检测到持续稳定的 50 或 60 赫兹干扰时，还会检查二次谐波。以上处理只用于解码或分析，不改动原文件。带伴奏模式用附近较清楚的音作参照，综合判断每个短音的持续能量和频谱占比。较轻、孤立但音高稳定的音会保留供试听。

[录音力度分析](audio-dynamics.js)与音高识别在同一浏览器工作线程运行。独奏测量发音中段的音量，带伴奏时测量目标音的基频和泛音。用多个时间窗的中位数减轻鼓点和爆音影响。力度是估计值，与原声的分贝数不一一对应。相对强弱不明显时，沿用乐句和节奏推算力度。

[audio-review.js](audio-review.js) 对比局部旋律的音高，提示可能混入的低音。手动将误收的音改为休止时，保留起止位置和跨小节的完整试听范围。重排节奏时按原声位置重新对应音高调整与手动休止。[source-follow.js](source-follow.js) 直接读取本机录音的播放位置，让草稿中的孔位跟随原声。原声在关闭导入窗口后释放，保存曲谱和导出备份时只保留乐谱与时间信息。

## 演奏与练习设计参考

- Toots Thielemans 在 [《Down Beat》1953 年 9 月 23 日第 4 页](https://www.worldradiohistory.com/Archive-All-Music/DownBeat/50s/53/Down-Beat-1953-09-23-20-19.pdf#page=4)谈到吹吸转换中的乐句衔接。听风根据吹吸方向、换孔和气息持续时间安排连奏与换向提示。
- [徳永延生的快速同音练习](https://ameblo.jp/tokunaga-sound/entry-12984086443.html)介绍交替吐音。听风将没有明确力度指示的部分连续短音做轻重交替，保留音符位置和明确重音。
- [北村サユリ的半音阶口琴颤音课](https://www.blog.sayuri-harm.jp/2019/01/12/【クロマチックハーモニカ入門031】ビブラート奏/)讲解音量和音高的颤动。听风在部分长音后段引入气流和音高变化。
- [David Barrett 讲句末收音](https://www.bluesharmonica.com/daves_tip_day_beginner_tips_9_decay)建议从前一音的力度接入并逐渐收弱。听风在自动配力度时控制相接句尾长音的起音幅度。
- [蓝调口琴网的蓝网口琴课](https://www.kouqinke.com/)提供半音阶基础、读谱与呼吸等学习方向。听风用孔位对照、短句示范和循环练习帮助初学者。

这些资料提供演奏原理。播放器的起音、气流、颤音与动态数值由程序设计，没有使用上述演奏家的个人录音或复刻某一场演出。

自然演奏会根据前后两音的强弱、吹吸方向和实际时长，在交接处逐渐调节气流。已有逐音力度时会减轻程序自动添加的强拍和乐句起伏，避免把本来较弱的音吹得过重。明确写出的重音、个人谱中的演奏力度和休止仍按谱处理。校速和手动慢练按相同比例拉伸已有的主旋律起音与收音偏移，保持伴奏和节拍器的计拍基准。

## 在浏览器中运行的组件

| 组件 | 用途 | 许可 |
|---|---|---|
| [Bravura 1.0.2 字体包](https://www.npmjs.com/package/@vexflow-fonts/bravura) | 五线谱 SMuFL 字形 | [SIL Open Font License 1.1](assets/LICENSE.txt) |
| [abcjs 6.5.2](https://github.com/paulrosen/abcjs) | 解析 ABC 文件和民谣 | [MIT](assets/abcjs.LICENSE.txt) |
| [Spotify Basic Pitch 1.0.1](https://github.com/spotify/basic-pitch-ts) | 音频音符概率模型 | [Apache 2.0](assets/basic-pitch.LICENSE.txt) |
| [TensorFlow.js 4.22.0](https://github.com/tensorflow/tfjs) 和同版本 WebAssembly 后端 | 本地神经网络推理，可回落到 CPU | [Apache 2.0](assets/basic-pitch.LICENSE.txt) |

Basic Pitch 与 TensorFlow.js 的模型、权重、引擎和单线程 WebAssembly 文件在 assets/pitch-kit.js 中打包。模型权重未改动。应用另行实现旋律路径选择、时值对齐、独奏检测和谱面渲染。单文件版内嵌同样的脚本、字体与许可说明。

音频转谱的「估算速度」先计算录音内的起音间隔。若[本机检索](melody-search.js)能可靠定位相同旋律，[时间对齐](match-tempo.js)会根据录音和谱面中的一系列相同音程测出录音速度。[记谱](audio.js)时仅在覆盖足够长、拍值比例也吻合的情况下采用，保留检测到的起音时间。该步骤不替换旋律，不更改曲库里的速度，也不会改写手填的固定速度。

[离线打包](tests/package.py)对 16 位 PCM 做可逆差分、字节分列和 gzip 压缩。曲谱、伴奏、时钟和识别模型也采用无损压缩。[本地加载程序](tests/offline-loader.js)使用浏览器的 DecompressionStream 解压，第一次使用带伴奏音频识别时才展开模型。[完整性检查](tests/portable_audit.py)比较数据及解码后的每个音色采样与多文件版是否一致。
