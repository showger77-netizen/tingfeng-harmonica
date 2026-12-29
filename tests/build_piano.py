"""Get the CC BY 3.0 Salamander Grand Piano samples distributed by Tone.js.
Use the sample files unchanged. Credits are embedded in the portable edition."""
from pathlib import Path
import base64,requests,sys,concurrent.futures,json
sys.stdout.reconfigure(encoding="utf-8")
root=Path(__file__).resolve().parents[1]
tmp=root/'tests/results/piano'
tmp.mkdir(exist_ok=True)
def sample(midi):
    name=['C','Ds','Fs','A'][midi%12//3]+str(midi//12-1)+'.mp3'
    path=tmp/name
    if not path.exists():
        error=None
        for prefix in ['https://tonejs.github.io/audio/salamander/','https://raw.githubusercontent.com/Tonejs/audio/master/salamander/','https://tonejs.github.io/audio/salamander/']:
            try:
                r=requests.get(prefix+name,timeout=16)
                r.raise_for_status()
                if not (r.content.startswith((b'ID3',b'\xff')) and 4000<len(r.content)<900000):raise ValueError(name+' is not an MP3')
                path.write_bytes(r.content)
                break
            except Exception as e:error=e
        if not path.exists():raise error
    return midi,base64.b64encode(path.read_bytes()).decode()
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    items=dict(pool.map(sample,range(30,88,3)))
dest=root/'assets/piano.js'
dest.write_text('/* Salamander Grand Piano, Alexander Holm, CC BY 3.0, from Tone.js. Credits in SOURCES.md. */\nwindow.Wind.pianoSamples='+json.dumps(items,separators=(',',':'))+';\n',encoding='utf8')
print('Piano samples',len(items),list(items.keys()),dest.stat().st_size)
