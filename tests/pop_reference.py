"""Optional local phrase-time checks. Do not ship text or use singer names to infer a melody."""
from song_build import tmp, dump
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests
titles={40:('稳稳的幸福','陈奕迅'),41:('陪你度过漫长岁月','陈奕迅'),42:('最佳损友','陈奕迅'),43:('明年今日','陈奕迅'),
44:('红玫瑰','陈奕迅'),45:('葡萄成熟时','陈奕迅'),46:('你的背包','陈奕迅'),47:('陀飞轮','陈奕迅'),48:('单车','陈奕迅'),
49:('因为爱情','陈奕迅'),50:('你不是真正的快乐','五月天'),51:('知足','五月天'),52:('温柔','五月天'),53:('小酒窝','林俊杰'),
54:('可惜没如果','林俊杰'),55:('她说','林俊杰'),56:('多远都要在一起','邓紫棋'),57:('画','邓紫棋'),58:('童话','光良'),
59:('消愁','毛不易'),60:('像我这样的人','毛不易'),61:('不染','毛不易'),62:('无问','毛不易'),63:('十年','陈奕迅'),
64:('不要说话','陈奕迅'),65:('爱情转移','陈奕迅'),66:('可以了','陈奕迅'),67:('阴天快乐','陈奕迅'),68:('无条件','陈奕迅'),
69:('红日','李克勤'),71:('千千阙歌','陈慧娴'),72:('遇见','孙燕姿'),73:('梦一场','那英'),
74:('这世界那么多人','莫文蔚'),75:('情非得已','庾澄庆'),76:('珊瑚海','周杰伦'),77:('最伟大的作品','周杰伦'),
79:('小情歌','苏打绿'),80:('一千个伤心的理由','张学友'),81:('演员','薛之谦'),
82:('人质','张惠妹'),83:('黄昏','周传雄'),84:('后来','刘若英'),85:('晴天','周杰伦'),88:('打上花火','DAOKO'),89:('ブルーバード','いきものがかり'),90:('红豆','王菲'),
91:('穩穩的幸福','陳奕迅'),92:('陪你度過漫長歲月','陳奕迅'),93:('單車','陳奕迅'),94:('陰天快樂','陳奕迅'),
95:('無條件','陳奕迅'),96:('遇見','孫燕姿'),97:('知足','Mayday'),98:('你的背包','Eason Chan'),
99:('陪你度过漫长岁月','Eason Chan'),100:('稳稳的幸福','Eason Chan'),101:('最佳損友','陳奕迅'),102:('紅玫瑰','陳奕迅'),
103:('天黑黑','孫燕姿'),104:('七里香','周杰倫'),105:('青花瓷','周杰倫'),106:('等你下課','周杰倫'),
107:('一千個傷心的理由','張學友'),108:('好久不見','陳奕迅'),109:('後來','劉若英'),110:('蘭亭序','周杰倫'),
111:('明年今日','陳奕迅'),112:('富士山下','陳奕迅'),113:('手掌心','丁噹'),114:('貝加爾湖畔','李健'),115:('水星记','郭顶')}
def get(pair):
    key,(title,artist)=pair
    if not artist:return
    f=tmp/f'sync-{key}.json'
    if f.exists():return
    params={'track_name':title,'artist_name':artist}
    try:
        r=requests.get('https://lrclib.net/api/search', params=params,timeout=13,headers={'User-Agent':'Wind Harmonica Practice (local score timing)'})
        r.raise_for_status()
        rows=[{k:row[k]for k in ('id','trackName','artistName','albumName','duration','syncedLyrics')} for row in r.json() if row.get('syncedLyrics')]
        f.write_text(dump(rows),'utf8')
        print(key,title,len(rows),flush=True)
    except Exception as error:print(key,type(error).__name__,flush=True)
if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=3)as p:list(p.map(get,titles.items()))
