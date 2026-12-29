"""Prepare small, tuned PCM banks for browsers with no compressed audio decoder.
Reads previously downloaded sample archives as data only, never executes them.
"""
from pathlib import Path
import re, subprocess, json, zipfile, base64, sys
import numpy as np
import imageio_ffmpeg
from scipy import signal
from voice_reeds import voice
ROOT=Path(__file__).resolve().parents[1]
TMP=ROOT/'tests/results'
RATE=24000
FF=imageio_ffmpeg.get_ffmpeg_exe()
out={}
dest=ROOT/'assets/acoustic.js'
reed_only='reeds' in sys.argv
if reed_only:
    s=dest.read_text('utf8')
    out=json.loads(s[s.index('{'):s.rindex('}')+1])
    del out['reed'],out['bright']
def unpack(raw,channels):
    stream=subprocess.check_output([FF,'-v','error','-i','pipe:0','-ac',str(channels),'-ar',str(RATE),'-f','f32le','pipe:1'],input=raw)
    return np.frombuffer(stream,dtype='<f4').reshape(-1,channels).astype(float)
def rms(samples):
    return np.sqrt(np.mean(np.square(samples)))
def frequency(signal,expected):
    # Estimate the pitch after the initial settling sound. Parabolic sub-bin peak.
    cents=[]
    for t in np.arange(.32,1.38,.115):
        seg=signal[int(t*RATE):int(t*RATE)+7200,0]
        spectrum=np.abs(np.fft.rfft(seg*np.hanning(len(seg)),n=2*RATE))
        low=int(1.91*expected)
        p=low+np.argmax(spectrum[low:int(2.09*expected)])
        a,b,c=np.log(spectrum[p-1:p+2]+1e-10)
        cents.append(1200*np.log2((p+.5*(c-a)/(2*b-a-c))/(2*expected)))
    return round(float(np.median(cents)),3)
def sustain(y,strings):
    # Correlate the two ends before a raised-cosine crossfade.
    window=int(RATE*(.36 if strings else .105))
    start=int(RATE*(1.15 if strings else .655))
    end=min(int(RATE*(2.61 if strings else 2.13)),len(y)-int(RATE*.16))
    width=int(RATE*(.28 if strings else .09))
    a=y[start-window:start,0]
    b=y[end-window-width:end,0]
    corr=signal.correlate(b,a,mode='valid',method='fft')
    power=np.cumsum(np.r_[0,b*b])
    score=corr/np.sqrt((power[window:]-power[:-window])*sum(a*a)+1e-16)
    end=end-width+int(np.argmax(score))
    fade=.5-.5*np.cos(np.pi*np.arange(window)[:,None]/window)
    gain=np.sqrt((1-fade)**2+fade**2+2*max(0,float(score.max()))*fade*(1-fade))
    y[end-window:end]=(y[end-window:end]*(1-fade)+y[start-window:start]*fade)/gain
    return start,end,y[:end+24]
def prepare(bank,key,raw):
    reed=bank in ('reed','bright')
    plucked=bank in ('bass','guitar')
    piano=bank=='piano' or plucked
    channels=1 if reed or plucked else 2
    y=unpack(raw,channels)
    y=signal.sosfilt(signal.butter(2,95 if reed else 30,btype='highpass',fs=RATE,output='sos'),y,axis=0)
    peak=np.max(abs(y))
    assert peak>.001,(bank,key)
    env=np.convolve(np.max(np.abs(y),axis=1),np.ones(48)/48,'same')
    start=int(np.argmax(env>peak*(.073 if reed else .008)))
    y=y[max(0,start-(138 if reed else 62)):]
    cents=frequency(y,440*2**((key-69)/12))if reed else 0
    if reed:return y,cents
    store(bank,key,y,cents,piano,plucked)
def store(bank,key,y,cents,piano=False,plucked=False):
    reed=bank in ('reed','bright')
    channels=y.shape[1]
    a=b=0
    if piano:
        y=y[:int((2.52 if plucked else 4.2 if key<55 else 3.35)*RATE)]
        y[-4800:]*=np.linspace(1,0,4800)[:,None]
    else:
        a,b,y=sustain(y,bank=='strings')
    reference=rms(y[int(.25*RATE):int(1.4*RATE)] if reed else y[:int(.28*RATE)] if piano else y[int(.64*RATE):int(1.65*RATE)])
    assert reference>.0001
    # The common peak guard allows quiet raw recordings to use the full 16-bit range.
    scale=.92/np.max(abs(y))
    raw=np.round(y.T*scale*32767).astype('<i2').tobytes()
    out.setdefault(bank,{})[key]=[channels,a,b,cents,round(float(reference*scale),7),base64.b64encode(raw).decode('ascii')]
    print(bank,key,round(len(y)/RATE,2),cents,round(reference*scale,3))
for name,bank,commit in [('LeeOskar','reed','6a6f36088c99d4018c86c4c5496f97bceff4ee53'),('HohnerSilverstar','bright','84f2be6855bc066ada5fbfd56eacede5bcc65cc8')]:
    raw={}
    with zipfile.ZipFile(TMP/(name+'-source.zip'))as z:
        assert z.comment.decode()==commit
        assert b'CC0 1.0 Universal' in z.read(next(p for p in z.namelist()if p.endswith('LICENSE')))
        for path in z.namelist():
            if not path.endswith('.wav'):continue
            key=int(path[-7:-4])if name!='LeeOskar'else 12*(1+int(path[-6]))+{'C':0,'E':4,'G':7}[path[-7]]
            raw[key]=prepare(bank,key,z.read(path))
    for key,y in voice(raw,RATE,bank).items():
        store(bank,key,y,raw[key][1])
def accompaniment():
    s=(ROOT/'assets/piano.js').read_text('utf8')
    for key,data in json.loads(s[s.index('{'):s.rindex('}')+1]).items():
        prepare('piano',int(key),base64.b64decode(data,validate=True))
    s=(TMP/'strings-source.txt').read_text('utf8')
    for name,data in re.findall(r'"([A-G][b#]?\d)"\s*:\s*"data:audio/[^;"]+;base64,([A-Za-z0-9+/=]+)"',s):
        key=12*(1+int(name[-1]))+[0,2,4,5,7,9,11]['CDEFGAB'.index(name[0])]+name.count('#')-name.count('b')
        if key in range(42,73,3): prepare('strings',key,base64.b64decode(data,validate=True))
    for name,bank,keys in [('acoustic_guitar_nylon','guitar',range(42,79,3)),('acoustic_bass','bass',range(27,52,3))]:
        s=(TMP/(name+'-source.txt')).read_text('utf8')
        for name,data in re.findall(r'"([A-G][b#]?\d)"\s*:\s*"data:audio/[^;"]+;base64,([A-Za-z0-9+/=]+)"',s):
            key=12*(1+int(name[-1]))+[0,2,4,5,7,9,11]['CDEFGAB'.index(name[0])]+name.count('#')-name.count('b')
            if key in keys:prepare(bank,key,base64.b64decode(data,validate=True))
if not reed_only:accompaniment()
order=('reed','bright','piano','strings','guitar','bass')
assert [len(out[k])for k in order]==[10,10,20,11,13,9]
out={k:out[k] for k in order}
dest.write_text('/* CC0 Simone Piervergili harmonicas; CC BY 3.0 Alexander Holm piano and Frank Wen strings, nylon guitar, acoustic bass. See SOURCES.md for changes. */\nwindow.Wind.pcmBanks='+json.dumps(out,separators=(',',':'))+';\n',encoding='utf8')
print('Local PCM',dest.stat().st_size)
