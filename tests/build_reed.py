"""Read the MP3 payloads only from the CC BY 3.0 FluidR3 GM harmonica soundfont."""
from pathlib import Path
import base64, json, re, requests
root=Path(__file__).resolve().parents[1]
url='https://gleitz.github.io/midi-js-soundfonts/FluidR3_GM/harmonica-mp3.js'
r=requests.get(url,timeout=50)
r.raise_for_status()
values={}
for name,encoded in re.findall(r'''["']([A-G][b#]?\d)["']\s*:\s*["']data:audio/[^;"']+;base64,([A-Za-z0-9+/=]+)["']''',r.text):
    pitch={'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}[name[0]]+name.count('#')-name.count('b')
    m=12*(1+int(name[-1]))+pitch
    if 52<=m<=100 and m%2==0:
        value=base64.b64decode(encoded,validate=True)
        assert value.startswith((b'ID3',b'\xff'))
        values[m]=encoded
print('Harmonica',list(values),len(r.content),sum(map(len,values.values())))
if len(values)<18:raise ValueError(r.text[:150])
(root/'assets/reed.js').write_text('/* FluidR3 GM Harmonica, Frank Wen / MIDI.js Soundfonts. CC BY 3.0. */\nwindow.Wind.reedSamples='+json.dumps(values,separators=(',',':'))+';\n',encoding='utf8')
