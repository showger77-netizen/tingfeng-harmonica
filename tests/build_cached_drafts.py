"""Build a reproducible offline pack from the pinned local jianpu-db archive."""
from pathlib import Path
import base64
import gzip
import json
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REVISION = '927def61f3dcae7cbeb54e7ca7777205e4b76fc4'
TARGET = 3000
FAVORITES = """童话 海阔天空 千千阙歌 如愿 一路生花 漠河舞厅 这世界那么多人 追光者 体面 乌梅子酱 向云端 上春山
突然的自我 海浪 朋友 外婆的澎湖湾 沧海一声笑 铁血丹心 上海滩 红日 月半小夜曲 讲不出再见 光辉岁月 真的爱你 喜欢你
不再犹豫 喀秋莎 在莫斯科郊外的晚上 莫斯科郊外的晚上 梁祝 彩云追月 步步高 金蛇狂舞 赛马 喜洋洋 百鸟朝凤 渔舟唱晚
梅花三弄 故乡的原风景 风居住的街道 风之甬道 夜に駆ける Yesterday_Once_More Canon_D大调
孤勇者 起风了 少年 星辰大海 可能 大风吹 光年之外 小幸运 大鱼 这一路 若月亮没来 可能是风 月亮惹的祸
我记得 若把你 飞鸟和蝉 下山 白月光与朱砂痣 错位时空 走马 无名的人 如它所是 愿与愁 小美满 兰亭序
花海 红昭愿 牵丝戏 是妈妈是女儿 你的答案 山水之间 一笑江湖 半生雪 水星记 可可托海的牧羊人 成都
漂洋过海来看你 风继续吹 一生何求 偏偏喜欢你 万水千山总是情 一生所爱 难念的经 夕阳之歌 沉默是金
倩女幽魂 故乡的云 水手 大海 一剪梅 直到世界尽头 千与千寻 天空之城 朋友别哭 海底 普通朋友 平凡之路
梁祝 铃儿响叮当 Butterfly 原来的我 知足 倔强 无羁 赤伶""".split()

# Use the application's own title normalization, edition ranking and parser.
BOOT = """
global.window=global;
for(const file of ['core','rhythm','library','assets/pop','catalog','assets/jay','easybook',
    'assets/world','assets/editions','collections','artist-credits','assets/pop-timing',
    'assets/world-timing','timing','assets/recordings','assets/cached-tracks','assets/jianpu-index','drafts','finder'])
  require('./'+file+'.js');
const W=Wind, input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const {titleKey,credit}=W.finder;
"""
RANK = r"""
const favorites=new Set(input.favorites.map(titleKey));
const frequent=new Set(input.frequent.map(titleKey));
const heat=new Map();
for(const [title,,plays] of W.recordingIndex.hits){
  const key=titleKey(title);
  heat.set(key,Math.max(heat.get(key)||0,plays));
}
const local=new Set(W.library.map(s=>titleKey(s.name)+'|'+credit(s.author).by));
const eligible=d=>d.grade<=1&&d.notes>=70&&d.notes<=750;
const rows=(await W.finder.draftEntries()).filter(eligible);
const preferred=new Set(rows.map(d=>d.filename));
// Include alternate readings of popular works even when search shows just one.
for(const d of await W.drafts.index()){
  if(eligible(d)&&favorites.has(titleKey(d.title))&&!preferred.has(d.filename))rows.push(d);
}
const retained=new Set(input.retained);
const seen=new Set(),ranked=[];
for(const d of await W.drafts.index())if(retained.has(d.filename)&&eligible(d))rows.push(d);
for(const d of rows){
  const k=titleKey(d.title),artist=credit(d.artist).by;
  if(seen.has(d.filename)||(!retained.has(d.filename)&&local.has(k+'|'+artist)))continue;
  seen.add(d.filename);
  const priority=favorites.has(k)?4:frequent.has(k)||artist==='陈奕迅'?3:heat.has(k)?2:1;
  const weight=(artist?90:0)+(heat.has(k)?125+Math.round(Math.log2(1+heat.get(k))*2):0);
  const tags=W.finder.plazaTags({...d,draft:d});
  ranked.push({filename:d.filename,key:k,priority,weight,notes:d.notes,signed:!!artist,harmonica:d.title.includes('口琴'),...tags});
}
console.log(JSON.stringify({revision:W.jpIndex.revision,rows:ranked}));
"""
CHECK = """
const entries=new Map((await W.drafts.index()).map(d=>[d.filename,d]));
const zeroSlide=[];
function inspect(key,parsed){
  const notes=W.arrange(parsed,0).filter(n=>n.m!==null);
  const presses=notes.filter(n=>!n.hold&&n.f?.p).length;
  if(notes.length&&!presses&&notes.every(n=>n.f))zeroSlide.push(key);
}
const mids=Object.keys(W.cachedTracks);
if(mids.length!==1351)throw Error('Incomplete MIDI cache');
for(const mid of mids){
  const {tracks:[track]}=await W.finder.load({kind:'midi',mid});
  inspect(mid,W.parse(track.text,track.root,track.meter));
}
for(const [filename,text] of Object.entries(input)){
  const d=entries.get(filename);
  if(!d||d.grade>1||d.notes<70||d.notes>750)throw Error(filename);
  try{
    const score=W.drafts.read(text,d);
    if(!score.tracks.length)throw Error('empty score');
    for(const track of score.tracks){
      const notes=W.parse(track.text,track.root,track.meter);
      if(!W.timing.validate(track.timing,notes))throw Error('invalid timing');
      if(track===score.tracks[0])inspect(filename,notes);
    }
  }catch(e){throw Error(filename+' '+e.message);}
}
console.log(JSON.stringify(zeroSlide));
"""

def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode('utf8')

def node(code, data):
    js = BOOT + '\n(async()=>{\n' + code + '\n})().catch(e=>{console.error(e);process.exitCode=1});'
    return json.loads(subprocess.check_output(['node', '-e', js], cwd=ROOT, input=encode(data)))

def write_pack(scores, data):
    if len(scores) != TARGET:
        raise ValueError('Incomplete draft pack')
    zero = node(CHECK, scores)
    output = ROOT/'assets/cached-drafts.js'
    header = b'/* Offline gzipped cache of selected jianpu-db reference scores. See SOURCES.md. */\n'
    output.write_bytes(header + b'window.Wind.cachedDrafts=' +
                       encode(dict(revision=REVISION, count=TARGET, data=data, zeroSlide=zero)) + b';\n')
    print('validated', TARGET, '+ 1351 MIDI, zero slide', len(zero), 'bytes', output.stat().st_size)

def build():
    # Reindex a checkout without the upstream archive or any network access.
    if '--index-only' in sys.argv:
        pack = (ROOT/'assets/cached-drafts.js').read_bytes().split(b'window.Wind.cachedDrafts=', 1)[1]
        cached = json.loads(pack.rstrip(b';\r\n'))
        if cached['revision'] != REVISION:
            raise ValueError('Unexpected draft pack revision')
        data = cached['data']
        return write_pack(json.loads(gzip.decompress(base64.b64decode(data))), data)
    frequent = [word for line in (ROOT/'tests/frequent-songs.txt').read_text('utf8').splitlines()
                for word in line.split()[1:]]
    with zipfile.ZipFile(ROOT/'tests/results/jp-source.zip') as archive:
        if archive.comment.decode() != REVISION:
            raise ValueError('Unexpected jianpu-db archive revision')
        retained = (ROOT/'tests/drafts-wave-a.txt').read_text('utf8').splitlines()
        selection = node(RANK, dict(favorites=FAVORITES, frequent=frequent, retained=retained))
        if selection['revision'] != REVISION:
            raise ValueError('Index revision differs from archive')
        # Keep prior offline editions, then prefer new titles, including less
        # common instrumental and screen scores that have no chart ranking.
        def rank(row):
            name = row['filename']
            size = archive.getinfo('jianpu-db-master/scores/'+name+'.txt').compress_size
            return -row['priority'], size-row['weight'], name
        ranked = sorted(selection['rows'], key=rank)
        by_file = {r['filename']:r for r in ranked}
        rows = [by_file[name] for name in retained]
        titles = {r['key'] for r in rows}
        for group, limit in [('harmonica',50),('favorites',200),('screen',310),('classic',360),('folk',350),
                             ('west',120),('all',TARGET)]:
            count = 0
            for row in ranked:
                if count >= limit or len(rows) >= TARGET:
                    break
                if row['key'] in titles:
                    continue
                if group == 'favorites' and row['priority'] < 4:
                    break
                if group not in ('all','favorites') and not row[group]:
                    continue
                rows.append(row)
                titles.add(row['key'])
                count += 1
            print(group, count)
        scores = {name: archive.read('jianpu-db-master/scores/'+name+'.txt').decode('utf8')
                  for name in sorted(r['filename'] for r in rows)}
    data = base64.b64encode(gzip.compress(encode(scores), compresslevel=9, mtime=0)).decode('ascii')
    write_pack(scores, data)
    print('signed', sum(r['signed'] for r in rows),
          'priority groups', [sum(r['priority']==i for r in rows) for i in (4,3,2,1)])

if __name__ == '__main__':
    build()
