"""Use public recording line times to spot alternate edits, missing breaks and wrong metrical units.
Comparison against an album's total duration alone is misleading for vocal arrangements.
"""
from song_build import *
from collections import defaultdict
from vocal_pairs import norm
source={'song-zenzenzense':0,'song-yuki-no-hana':1,'song-gokuraku':2,'song-secret-base':3,'song-one-more-time':4,'song-dango':5,'song-qinghuaci':6,'song-bad-day':7,
'song-waiting':8,'song-my-heart':9,'song-qifengle':10,'song-country-roads':11,'song-that-way':12,'song-qilixiang':15,'jay-daoxiang':17,'jay-lantingxu':18,'song-fool-again':19,'song-lemon-tree':21,
'jay-feng':'feng','jay-dengnixiake':'nixiake','jay-anhao':'anhao','jay-fanfangxiangdezhong':'zhong','jay-juliwobupei':'wo','jay-geiwoyishougedeshijian':'yishou','jay-yedediqizhang':'ye','song-senbonzakura':'senbon'}
def samples(key):
    src=source.get(key,key)
    path=tmp/(f'sync-{src}.json' if type(src)==int else f'ref-{src}.json')
    if not path.exists():return
    for j,r in enumerate(json.loads(path.read_text('utf8'))):
        if not r.get('syncedLyrics') or not r.get('duration'):continue
        if re.search(r'(?i)\b(live|remix|demo|remaster|sped|slowed|mix|cover|version|acoustic|karaoke|edit)\b|演唱会',r['trackName']):continue
        pts=[]
        for tag in r['syncedLyrics'].splitlines():
            m=re.match(r'\[(\d+):([\d.]+)\]\s*(.*)',tag)
            if not m:continue
            t=int(m[1])*60+float(m[2]);w=m[3].strip()
            if not re.search(r'\w',w) or re.search(r'作[词曲]|编曲|制作人|原唱|音乐总监|录音|混音|出品|翻唱|词：|曲：|lrc:|歌词',w):continue
            pts.append((t,w))
        if len(pts)<6:continue
        yield j,r,pts
def typical(key):
    versions=list(samples(key))
    if not versions:return None
    spans=[a[-1][0]-a[0][0]for j,r,a in versions]
    mid=np.median(spans)
    return min(versions,key=lambda elem:abs(elem[2][-1][0]-elem[2][0][0]-mid))
def candidates():
    world=json.loads((tmp/'world-audit.json').read_text('utf8'))
    for key in world:
        rep=typical(key)
        if not rep:continue
        j,r,lines=rep;x,t=lines[0][0],lines[-1][0]
        dt=world[key]['seconds']-(t-x)
        print('%25s %3d %3d | %3d … %3d | %4d | %+4d'%(key,j,len(lines),x,t,world[key]['seconds'],dt), '!' if dt < -5 or dt>24 else '')
if __name__=='__main__':candidates()
