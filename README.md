# 听风 · 口琴练习室

**C 调 12 孔半音阶口琴的三行对照跟练与转谱工作站**

把简谱、五线谱和吹吸孔位放在同一条时间线上。打开 [index.html](index.html) 就能选曲跟吹，也可以把自己的录音、照片和谱稿整理成练习谱。网页使用原生 JavaScript，无需账号或后端。

**519 首内置精修曲目** · **4,351 份离线参考谱** · **3,117 份零按键参考谱**

> [!IMPORTANT]
> **非商业开源与曲谱权利声明**
>
> 本项目仅供**个人口琴练习与非商业技术交流**，**严禁任何商业用途**（包括商业分发、收费教学捆绑或商业变现）。原创程序代码采用 [PolyForm Noncommercial 1.0.0](LICENSE) 许可。本仓库完整保留内置曲库、参考谱、模型与音源；各项资料分别适用其原有许可，具体出处见 [SOURCES.md](SOURCES.md) 和 `assets/*LICENSE.txt`。除另有授权或依法允许外，曲谱仅供个人、非商业口琴学习交流；公开托管、再分发前请核实相关权利。单文件版也包含这些资料。
>
> 权利人可通过本仓库的 Issues 联系维护者，注明作品、相关文件和权利依据。收到反馈后将及时核查并处理更正或移除请求。

## 从选谱到跟练

| 想做什么 | 操作 |
| --- | --- |
| 找一首适合入门的曲子 | 在「淘谱广场」打开「只看零按键」。筛选按默认 C 调 12 孔的首轨原调计算，排除超音域音，连音只统计独立起音。 |
| 比较几个版本 | 点「试吹」直接跟谱。「返回淘谱」保留搜索词、筛选、分类与页码。喜欢的谱可收入「我的」，点爱心同时收藏。 |
| 练熟一个难点 | 用 A–B 框选小节或起止音，再开「渐进提速」。原速或更快时从 70% 起步，已慢练时沿用当前速度。每两遍增加原速的 5%，到 1× 自动结束提速，循环继续。 |
| 减少变音键操作 | 工具栏可一键切换到少按键或零按键调，再点还原。窄屏点「移调」，对比原调、整八度适配和少按键三种指法的按键次数。 |
| 跟着示范吹 | 内置精修曲库提供口琴示范、伴奏和居中跟谱，可调速、调音量、开节拍器，也可用麦克风检查音高。 |
| 制作自己的谱 | 麦克风哼唱、录音转谱、拍照识谱，或导入 MIDI、MusicXML 和 ABC。识别后可校对音高、节奏和指法。 |

广场包含 1,351 份 MIDI 转谱和 3,000 份民间简谱稿。参考谱未经逐首校对，可能有缺段、署名或节奏误差。零按键只说明指法，曲速、换气和音程仍会影响演奏难度。详见[使用说明](使用说明.md)。

## 本地打开与手机安装

- **直接练琴**　保留目录结构，双击 `index.html`。已有的单文件发行版 [听风口琴-单文件版.html](听风口琴-单文件版.html) 可单独复制到其他离线目录。源码与最近打包的发行版可能存在版本差异。
- **本地网页**　在仓库根目录执行下方命令，打开 [http://localhost:8000/](http://localhost:8000/)。建议使用新版 Chrome 或 Edge。

```sh
python -m http.server 8000 --bind 127.0.0.1
```

- **安装到手机**　用手机访问部署后的 HTTPS 地址。Android 在 Chrome 菜单选「安装应用」或「添加到主屏幕」，iPhone 在 Safari 分享菜单选「添加到主屏幕」。首次联网打开后等待资源缓存完成，再断网重开验证。浏览器清理站点数据后需要重新缓存。
- **离线范围**　PWA 缓存网页、音色、识别模型、内置库和离线参考谱。联网补搜、源站重读和外部检索仍需网络。直接打开本地文件不会注册 Service Worker。
- **练习数据**　自建曲谱、收藏和进度存在当前浏览器。换设备、切换域名、从本地版迁到网页版或清理数据前，请先导出曲库备份，再在新环境导入。

## 部署静态站点

确认完整曲库的公开托管权限后，选择一个平台。三个平台共用 [站点组装脚本](scripts/stage-site.mjs)，只复制运行文件、资源、单文件版和权利说明，输出目录为 `output/site`。脚本根据文件内容更新缓存版本，无需安装 npm 依赖。

| 平台 | 设置 |
| --- | --- |
| GitHub Pages | 在仓库 **Settings → Pages → Source** 选择 **GitHub Actions**。推送到 `main` 或 `master` 自动部署，也可在 **Actions → Deploy GitHub Pages → Run workflow** 手动发布。[查看工作流](.github/workflows/deploy-pages.yml) |
| Cloudflare Pages | 导入 Git 仓库，框架选 None，构建命令填 `node scripts/stage-site.mjs`，输出目录填 `output/site`。 |
| Vercel | 导入 Git 仓库，Framework Preset 选 Other，覆盖 Build Command 为 `node scripts/stage-site.mjs`，Output Directory 为 `output/site`。 |

可在本地先运行 `node scripts/stage-site.mjs`，再执行 `python -m http.server 8000 --bind 127.0.0.1 --directory output/site`。所有运行路径均为相对路径，支持 GitHub Pages 的项目子目录。直接托管源码时，更新资源请同步修改 [sw.js](sw.js) 的版本号和资源清单。已有页面关闭后，新版 Service Worker 才会接管。

## 开发与回归

建议使用 Node.js 24、Python 3.12 和 Chromium。以下命令在仓库根目录执行。

```sh
python -m pip install playwright numpy pillow
python -m playwright install chromium
node tests/tempo_review.js
node tests/ag_attack_audit.js
node tests/song_search.js
node tests/recording_search.js
node tests/ag_search_dedup.js
node tests/ag_draft_mirrors.js
node tests/midi_catalog.js
python tests/check.py verify
python tests/curated_catalog.py
python tests/library_search.py
python tests/online_scores.py
python tests/ag_rough_ux.py
python tests/ag_plaza_and_online.py
python tests/ag_practice_and_pwa.py
```

`tests/check.py verify` 调用 [flows.py](tests/flows.py) 中的交互断言。新测试会启动临时本地 HTTP 服务并在关闭服务后检查离线重开。可用 `python tests/build_cached_drafts.py --index-only` 从现有谱包重算全部零按键标记，原始数据压缩包无需入库。用 `python tests/build_icons.py` 重建安装图标。

### 单文件发布

先构建候选文件并检查。候选位于 `tests/results/package-trial.html`。

```sh
python tests/package.py trial
python tests/ag_practice_and_pwa.py trial
```

发布负责人终审并备份旧版后，才执行下方命令。第一条会覆盖仓库根目录的正式单文件。静态部署脚本只复制现有发行版。

```sh
python tests/package.py
python tests/package.py check
python tests/ag_practice_and_pwa.py pack
python tests/portable.py
```

