# 听风口琴 · Antigravity 项目交接

**接手负责人**　Antigravity　　**交出方**　Codex　　**交接日期**　2026-12-28  
**项目目录**　`D:\口琴`　　**应用形态**　本地静态网站和离线单文件　　**当前阶段**　搜索质量复核、联网方案验证

## 1. 接手后先做什么

用户已指定 Antigravity 主导产品、技术方案、执行、测试和交付。可以自主分解工作、选模型、做取舍，直接向用户汇报。无需再等 Codex 派单或审签。用户不希望反复解释背景，也不希望额外调动其他 Codex 子代理。

**当前决定**　用户在本轮明确选择「先看实测结果和方案，我确认后再改网站」，并选定「优先用可用的公版老谱转谱，其余支持上传自己的音频或直接哼唱」。之后用户在 Antigravity 会话里单独同意先推进一块，已完成第 3 节的搜索改动。当前交接范围不含继续改站、替换正式包、启动新服务或公开部署。若用户此后另有明确指令，按最新指令更新范围。

**首项工作**　读完这份文档及[上轮搜索报告](tests/results/ag_search_review.md)，先向用户展示第 3 至 5 节的实测结论、风险和推荐路径，把“先修搜索”“再接资料源”“如何获得旋律”讲清楚。等待用户对下一步实施范围的确认。已验证的结果可以直接引用，避免重复调查。

| 入口 | 状态 | 用途 |
| --- | --- | --- |
| [index.html](index.html) | 已含 Antigravity 的最新本地搜索改动 | 开发和功能验收 |
| [听风口琴-单文件版.html](听风口琴-单文件版.html) | 旧包，含居中跟谱，尚未同步最新搜索 | 当前离线交付基线，暂时保留 |
| [使用说明](使用说明.md) · [协作与验收](协作与验收.md) · [来源及许可](SOURCES.md) | 已有完整操作说明、数据出处与历史测试 | 查实功能和复核权利依据 |
| [tests/results](tests/results/) | 各时间点的报告及截图 | 留意产物对应的入口与运行时间，不能一概视为最新 |

目前项目根目录没有 `.git`。我在交接时复查了文件和两版界面，未覆盖 Antigravity 的成果，也未重打正式包。旧包为 17,035,444 字节，SHA-256 为 `19057ab42f7f4c9f7b2de48e422fdb3e9e6c12f7cbd4ab0524544869c3277c90`。本次 `tests/package.py check` 退出码 1，报告包已落后。逐一对照入口引用的非 assets 脚本，发现包内缺少新版 `finder.js`、`recording-search.js`、`studio.js`。以后请从源码构建，勿反向用旧包覆盖源码。

## 2. 产品与用户真正关心的体验

服务会吹 **C 调 12 孔半音阶口琴**、不熟悉五线谱的人。希望输入熟悉的歌，认对版本，看到指法，能跟着自然的示范和轻伴奏练完整首，再把谱带走。优先花精力解决经常出错的路径，不用低频功能凑产品规模。

- **读谱**　普通数字表示吹，圈住数字表示吸，下方箭头表示按变音键。保留三行对照及单独谱面，按键多少不影响收歌优先级。
- **曲库**　中文、英文、日文，重视常听的歌手、代表作和完整主旋律。没有固定数量指标。避免短选段冒充整首、同名冷门版本堆满屏幕、同一曲调重复占位。指定歌手时，即使该版本没谱，也不能偷换另一位歌手。用户自己保存的谱保留独立身份。
- **节奏与声音**　1× 尊重有依据的原始速度及局部快慢。不要擅自提速。短前奏、轻声伴奏、间奏不断、自然连奏、吹吸换向、强弱及收尾都重要。优先修共性原因。《小幸运》曾被指出断音多，《天空之城》按用户指定的电影片头配乐方向处理，不能切成演唱版。现谱 43 小节有用户原图范围限制，116 BPM 是本地参考，未逐拍对齐电影录音。
- **跟谱**　演奏行在工具栏和播放器之间居中，首尾可居中，同一行只移动音符高亮，换行平滑。手动翻谱、浏览和搜索时音乐继续，不抢滚动位置。点「回到当前音」恢复。保留关闭跟随、专注、A–B、拖动、减少动画和短横屏优先孔号箭头。原声跟谱只滚预览框。
- **保存与导出**　「我的」能单独删除。支持导入音频、谱图及谱文件，试听和校对后保存。保留可回读 PNG、长谱分页、打印、TXT、MIDI、MusicXML、示范或伴奏 WAV，以及备份恢复。新功能不应破坏离线使用。

当前内置 297 份曲谱和 4 组练习，136 个歌手、组合或作曲者索引，精选 36 首。陈奕迅 17 首、周杰伦 32 首、王菲 10 首。见[曲库统计](tests/results/curated-catalog.json)。热度来自本地历史资料及整理，没有实时榜单承诺。用户原图对应《天空之城》《永远常在》《Free Loop》，不凭猜测补齐未提供的段落。

## 3. 对 Antigravity 最新一块的独立复核

已查看原会话末尾、[AG67 后续报告](tests/results/ag_search_review.md)、三个改动脚本及[新回归测试](tests/ag_search_dedup.js)。这一块对应用户在原会话提出的「你先推进一块吧」。

| 文件 | 已经完成 | 接手时注意 |
| --- | --- | --- |
| [finder.js](finder.js) | 过滤占位署名，修正两条已知日语合作曲归属，兼容无空格 ×，归并部分混音后缀及 The 前缀，合作匹配加权，保护优先 MIDI 来源，分组保留参考稿与资料 | `by` 主要基于首位歌手，去掉 The、合作者或版本后缀有误合并风险。相同歌名、主唱相同不必然表示同一录音 |
| [recording-search.js](recording-search.js) | MusicBrainz 响应去占位署名、合作者拆分及评分，修正合唱版被纯上游分数压过的情况 | 仍使用原端点，未接多源后端。评分不能替代对指定歌手的严格检查 |
| [studio.js](studio.js) | `partition()` 扩充已收录合作曲的署名匹配，减少跨栏重复 | 需要区分合唱与同一成员的独唱。这里还会把 finder 返回的 local 追加到可练区 |
| [tests/ag_search_dedup.js](tests/ag_search_dedup.js) | 10 组离线断言，包含日语合作、混音后缀、来源与乐队名保护 | 部分断言明确保留多于两个跨栏候选。后续应分别验收内部候选和用户默认所见 |

Codex 在交接时重跑了 `ag_search_dedup.js`、`song_search.js`、`recording_search.js`，三项均通过。Antigravity 报告另列 `library_search.py`、`online_scores.py`、`curated_catalog.py`、`performers_ui.py` 通过。后者为上轮记录，其中联网用例使用模拟响应。此次另用隔离浏览器对照打开两个入口，在扩展搜索三栏直接观察到以下结果。

| 查询 | 旧单文件版 | 现源码版 |
| --- | --- | --- |
| 打上花火 | Unknown Artist | DAOKO × 米津玄师，仅资料 |
| DAOKO 打上花火 | 空 | 命中合作版资料 |
| 宇多田ヒカル First Love | 原版和 2022 Mix 分两条 | 同一歌手合并为一条 |
| 约定 | 周蕙可练、王菲资料，未看到陈奕迅同名稿 | 周蕙可练、陈奕迅未校对稿、王菲及张靓颖资料，共四位 |
| Stay | 合作稿与 The Kid LAROI 资料占位 | 合作稿靠前，另有 Zedd、Post Malone 资料 |
| Hello Lionel Richie | 本地无结果 | 本地仍无结果，外部资料查询能找到这一版 |
| Let It Be | 可练首条正确，资料里有无关作品 | 可练仍正确，资料的前两条仍不相关 |

### 优先修的两个问题

**一、外部候选能越过查询约束。** 在开发入口的隔离浏览器里输入 `Adele Lemon`，初始三栏均为 0。仅在隔离页面模拟 MusicBrainz 返回《Lemon》米津玄师、《Rolling in the Deep》Adele 和《Imagine》John Lennon，再点「联网补搜歌名」。可练区变成 3 条，状态还提示补搜到 0 条资料。这是人为构造的失败用例，不代表真实接口一定会返回这三条。

- 复现入口为 `#online → #remote → #moreArtists`。也可在加载完成的隔离页面直接执行以下只读检查，避免依赖外网或写入个人曲库。

```js
const remote = [
  {title: 'Lemon', artist: '米津玄師'},
  {title: 'Rolling in the Deep', artist: 'Adele'},
  {title: 'Imagine', artist: 'John Lennon'}
]
const rows = await Wind.finder.search('Adele Lemon', {remote})
console.table(rows.map(({title,artist,kind,priority}) => ({title,artist,kind,priority})))
```

- `finder.search()` 把同名同署名的外部候选映射成本地条目，`dedup()` 对 `remote` 放行了不匹配的 `priority === 10`，只在组内已有强匹配时才过滤。`studio.js` 随后把这些 local 追加到可练区。
- 建议先约束指定歌手和作品，再按资料可用性排序。不能把远端身份本身当作相关性。准确匹配为零时保留空态，近似结果可单独折叠。补测上例、`周杰伦 十年`、`陈奕迅 晴天`、`Taylor Swift Hello`，以及正确的歌手别名和合作曲，防止矫枉过正。

**二、同名上限仍有落差。** 当前逻辑是 local、midi、draft 合计最多两条，info 另取两条。用户要同名最多两位，通常一位就够。推荐内部保留完整候选，界面按作品汇总，每个同名标题默认全局展示一到两位最相关歌手，标明可练、待核或只有资料。明确输入歌手可直达其版本，用户在「我的」里仍能查看自己的全部记录。不要通过删除原始条目实现限流。

另需留意未署名谱。《遇见》可同时看到未署名稿和孙燕姿资料；不可因为同名就认定该稿属于孙燕姿。上轮报告提到的 377 条推断提示尚未独立核实，保留「参考演唱」与出处，避免自动升为已校对。

## 4. 搜索基线与真实联网验证

### 本地基线

使用 `tests/browser_lab.py` 的独立浏览器环境，两个入口分别在主搜索框逐个输入下列 24 个常见歌名。两版均有 **15 个主搜索首条命中对应可练谱**。这是小样本的曲库覆盖观察，不能当作全库准确率或转谱成功率。没有点击播放来评价各谱的音乐质量。

| 样本 | 主搜索可直接找到 | 主搜索未找到 |
| --- | --- | --- |
| 华语，6/8 | 十年、后来、晴天、小幸运、吻别、红豆 | 遇见、童话 |
| 英语，5/8 | Love Story、Yesterday、Perfect、Let It Be、My Heart Will Go On | Hello、Stay、Someone Like You |
| 日语及日本配乐，4/8 | Lemon、青鸟、天空之城、永远常在 | 打上花火、First Love、夜に駆ける、アイドル |

主搜索仅看内置和「我的」。扩展搜索会另查本地索引，初始结果数量与是否联网无关。补搜应统计新增有效候选，空结果、临时故障与重复结果要分别提示。验收分开统计歌手及作品首条正确率、有可练谱的比例、指定歌手错配数、同名默认曝光数、无关结果数和外部服务可用性。

### 实际向外部服务发出的请求

以下为交接前一次小样本实测，只读公开资料，不含音乐内容。可用性随时间、地区、网络而变。除标注的浏览器测试外，其余均为独立 HTTP 试查，未把新源接入产品。

| 数据源 | 实际结果 | 能得出的结论 |
| --- | --- | --- |
| [MusicBrainz](https://musicbrainz.org/doc/MusicBrainz_API) | 网站原入口查陈奕迅、Taylor Swift 均曾返回 503。另做歌名与歌手精确查询，《十年》返回 200，《Lemon》《Hello》返回 503 | 有时能命中，单源不稳。保留超时、限流、失败回退；不要用错误响应清空本地结果 |
| [Apple Search API](https://developer.apple.com/library/archive/documentation/AudioVideo/Conceptual/iTuneSearchAPI/Searching.html) | 中国区查《十年》《晴天》均为 200 空数组。香港或台湾区带歌手可命中。美国区分别查 Hello Adele、Hello Lionel Richie 均首条正确。日本区查 Lemon、First Love 首条正确 | 可评估作补充元数据源，先核查服务条款及展示要求。地区和用字会影响召回，成功状态码不代表找对歌 |
| 同上，日本区 | `打上花火 DAOKO` 第一条米津玄师独唱，第二条 DAOKO×米津玄師。一次耗时约 5.9 秒 | 明确指定 DAOKO 时，合唱版应优先；不能照搬接口顺序或保证瞬时响应 |
| [Internet Archive 档案](https://archive.org/details/AuldLangSyne29577) | 查到 1806 年 J. Elouis 编配的《Auld Lang Syne》。[馆藏元数据](https://archive.org/metadata/AuldLangSyne29577) 列出 PDF、扫描图及 OCR XML，未见 MusicXML、ABC 或 MIDI；权利字段为空 | 属历史谱源候选。仅核实目录和文件类型，未下载或验证谱面。不能把 OCR XML 当乐谱 XML，不能把年代直接当使用许可 |
| 美国国会图书馆等目录 | 本次限定检索超时或无有效结果 | 不能据此承诺稳定覆盖，也不能推断全站无谱 |

### 推荐的联网方案，待用户确认

1. **先证明搜对。** 保留本地即时搜索及离线包，统一入口是待确认的交互方案。先解决第 3 节的强制歌手约束、同名额度和无关词误命中。作品名、规范歌手及合作者、版本、来源 ID、原始署名分开保存。简繁、拼音、日文写法和艺名只做召回辅助。现场版、翻唱、重混与不同歌手的同名原作分开识别。先判断相关性，再看资料可靠度、可练状态和热度。
2. **补充资料。** 在用户主动发起联网查询时，由可选轻量服务按语言和地区查候选，优先命中即停止，缓存、合并同请求、限流、取消过期请求和有上限地重试。仅发送必要的搜索词，勿发送本地音频、收藏、进度及备份。只连接固定的受信数据源，限制响应大小、格式与超时。服务不可用时本地继续工作。现无已上线的多源后端、账户同步或自动更新服务。
3. **展示来源与下一步。** 已校对或自己的谱可直接练；未校对稿先试听、校对，再存入「我的」；仅有资料时显示歌名和歌手，明确提示需要旋律来源。不要把统计中的资料条目算成可练谱。若考虑增量更新，先设计清单、版本、来源、校验、失败回滚和旧曲 ID 迁移，再确定是否需要在线服务。换成 HTTP 入口不会自动继承本地文件的浏览器存储。

## 5. 即时转谱的可行路线

**用户希望无需先有谱。** 目前能导入音频、对照原声和校对，也有麦克风检查音高。直接按住录下哼唱并生成草稿这一整条流程还没接通。仅靠歌名、歌手、封面和时长不能确定音高、时值和休止。

- **优先做可证明的老谱样例。** 明确作品、编者、年代、具体公版版本及来源权利依据，优先选可核实、至少 95 年前的公版原谱，避开受保护的新编版和录音。结构化清晰的单旋律谱可走现有解析器；扫描件需另行处理版面、多声部和人工复核。先跑通一份可用样例再谈覆盖。目录能搜到不等于可以转谱。现有 The Session 入口也应按具体版本核查。
- **用户自己的录音或哼唱。** 保留本地解码，独奏/哼唱与带伴奏录音分开处理。建议加显式开始、结束、取消、拒绝权限回退和及时释放麦克风。录完走现有识别、节拍估计、分句、C 调孔位编排、逐音校对和原声跟谱。只转写实际提供的范围，短哼唱只能识别该片段；若用于匹配已有曲目，标明匹配结果和可练谱来源。
- **严守来源。** 无可使用的旋律时，提供导入音频、乐谱或自行哼唱的入口。不要抓取受保护的音乐或用试听链接补写整首，不根据曲名猜旋律。对网站已有外部谱源和数据集在扩大分发前单独复核来源及权限，见 [SOURCES.md](SOURCES.md)。
- **质量判断。** 参考 Antigravity 的建议，检查音域、过密音群、疑似节拍突变、残片、长休止和可疑断音，给出可定位、可修正的提示。弱起、变拍、切分、反复和器乐间奏并非天然错误。先提示，避免擅自改速或删音。用合成基础练习、用户提供的材料或核准的公版样例实测音高、起音、时值、休止、八度、处理耗时和保存再打开的一致性。尚未建立新的自动分级或完整性保证。

## 6. 技术地图和数据安全

采用普通 HTML、CSS 与按顺序加载的 JavaScript，模块共享 `window.Wind`。从 [index.html](index.html) 检查装载次序。离线打包器会拼接脚本和内嵌资源，新增依赖时两个入口都要核对。

| 功能 | 从哪里读 |
| --- | --- |
| 主界面、状态、选曲、跟谱开关 | `app.js`，`style.css`，`index.html`。`Wind.app` 提供当前歌曲、音符、播放器和偏好 |
| 解析与指法、谱面、行居中 | `core.js` 的 parse/arrange，`score.js` 的 SVG system，`row-follow.js` 供主谱和原声预览复用 |
| 曲库、别名、搜索 | `library.js`、`catalog.js`、`collections.js`、`artist-credits.js`、`song-search.js`。扩展搜索见第 3 节另加 `drafts.js`、`midi-catalog.js`、`assets/recordings.js` |
| 演奏 | `timing.js`、`calibration.js`、`rhythm.js`、`playback.js`、`instruments.js`、`ensemble.js`、`bounce.js`。音频时钟驱动播放，界面滚动不应影响时值 |
| 导入和校对 | `studio.js`、`formats.js`、`text-score.js`、`picture.js`、`vision.js`、`audio.js`、`audio-review.js`、`audio-dynamics.js`、`octave-fit.js` |
| 识曲、校速、原声跟谱 | `melody-search.js`、`match-tempo.js`、`source-follow.js`。本地旋律比对与互联网查歌名是不同路径 |
| 导出和单文件 | `export-panel.js`、`notation-export.js`、`tests/package.py`、`tests/offline-loader.js`、`tests/portable_audit.py` |

**个人数据**　浏览器 `localStorage` 主键为 `wind12.studio.v2`，异常保护键为 `wind12.studio.v2.recovery` 及其带后缀副本。保留「我的」、偏好、收藏、最近播放、练习记录、A–B 区间和分曲进度。勿清空真实浏览器做测试，不在报告里贴个人备份。更换文件路径、浏览器或协议前先处理备份、恢复和迁移验证。项目没有 Git 快照，正式替换前另存可恢复的旧包和本次源码差异。

## 7. 本机复测与发布流程

在 PowerShell 进入工作目录，已核实本机 Node v24.17.0、Python 3.12.14。下例通过当前 Windows 用户目录定位已有 Python，避免调用系统应用商店别名。`tests/browser_lab.py` 使用隔离的 Chromium 浏览器和本地文件，默认断网，带 `pack` 参数时打开现有单文件。脚本可能刷新 `tests/results` 的测试产物，注意区分版本。

```powershell
Set-Location -LiteralPath 'D:\口琴'
$py = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = "$PWD\tests\results\webdeps;$PWD\tests\results\musicdeps"
node --version
& $py --version
node tests/song_search.js
node tests/recording_search.js
node tests/ag_search_dedup.js
& $py tests/library_search.py
& $py tests/online_scores.py
& $py tests/curated_catalog.py
& $py tests/performers_ui.py
```

逐条检查退出码。模拟接口用例和向外网发送真实资料请求的结果分开记录。每次修复保留最小复现及相反例，避免只对具体歌名写例外。按改动选择增测范围。

| 风险 | 测试文件，均在 `tests/` 下 |
| --- | --- |
| 断网、弱网、取消、返回列表、同名 | `online_scores.py`、`library_search.py`、`import_cancel.py`，补第 3 节的无关远端候选和跨栏限额 |
| 跟谱、手势和练习 | `ag_center.py`、`row_motion.py`、`ag_mobile_follow.py`、`ag_touch.py`、`short_screen.py`、`scrub.py`、`source_follow_ui.py` |
| 识别、校对、力度和时间 | `recognition_audio.py`、`audio_review_ui.py`、`ag_vowels.py`、`dynamics_roundtrip.py`、`import_pulse.py`、`live_clock.py` |
| 导入导出及用户数据 | `downloads.py`、`format_roundtrip.py`、`meter_formats.py`、`ag_backup.py`、`ag_recovery.py`、`restore_resume.py`、`catalog_migration.py` |

已交付的居中跟谱在 1366×850、390×844 浏览器视口抽测首行、中段和末行，停稳误差最大 0.5 个 CSS 像素，自动测试容差 2 像素。短屏 70 种布局上轮通过。移动端使用模拟视口和触摸输入，未做全套手机真机验收。强弱和连奏测试可发现数值异常，仍需听感复核。

**仅在确认发布范围、源码验收通过并保留旧包之后**，再执行以下命令。`package.py` 不带参数会替换正式单文件。若只需构建候选，先用 `& $py tests/package.py trial`，在 `tests/results/package-trial.html` 检查；`pack` 参数仍指向正式单文件，不能当作试包验证。

```powershell
& $py tests/package.py
& $py tests/package.py check
& $py tests/portable_audit.py
& $py tests/portable.py
& $py tests/online_scores.py pack
& $py tests/ag_center.py pack
& $py tests/row_motion.py pack
& $py tests/source_follow_ui.py pack
& $py tests/downloads.py pack
Get-FileHash -LiteralPath '听风口琴-单文件版.html' -Algorithm SHA256
```

截断于首次失败，先排查。构建一致性只说明源码打入了包。离线审计还会核对曲库、速度、伴奏、音色采样及识别模型；交互测试负责确认用户实际能找到、打开、跟吹、保存和重新导入。最后对照开发入口与正式包的代表性查询，更新使用说明、验收记录及适用的数据来源说明，写清哪些已生效、哪些未做和已知限制。

## 8. 向用户汇报的建议顺序

1. 先说明目前能用什么，明确用户打开的是开发入口还是单文件版。
2. 展示两三个具体例子，例如《打上花火》合作署名、`Adele Lemon` 错配和《约定》同名上限。列出推荐处理方式和仍需确认的联网范围。
3. 用户确认后按优先级执行。首选修正错配与跨栏可见数量，随后验证可选资料服务和一份可用老谱，再完善录音或哼唱。其他功能若与这个路径无关可暂缓。
4. 完成一个阶段后用结果、复现步骤、实测证据和剩余限制汇报。当前的主导人是 Antigravity，后续以用户在接手会话中的决定为准。
