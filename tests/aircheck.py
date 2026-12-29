"""Exercise the live player from its DOM. Capture only this page's Web Audio
output (after its master limiter) and the two mix buses in an offline browser."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json,sys,math,wave,base64
import numpy as np
sys.stdout.reconfigure(encoding="utf8")
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'tests/results'
AUDIO=ROOT/'output/audio'
AUDIO.mkdir(exist_ok=True,parents=True)
pack='pack' in sys.argv
with sync_playwright() as api:
    exe=next((x for x in [r'C:\Program Files\Google\Chrome\Application\chrome.exe',r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',api.chromium.executable_path] if Path(x).is_file()),None)
    browser=api.chromium.launch(headless=True,executable_path=exe)
    page=browser.new_page(viewport={'width':1280,'height':850})
    page.context.set_offline(True)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.add_init_script("""()=>{
        // noop
    }""")
    page.add_init_script("""{
        const real=AudioNode.prototype.connect;
        AudioNode.prototype.connect=function(destination,...args){
          const result=real.call(this,destination,...args);
          if(destination instanceof AudioDestinationNode&&this instanceof DynamicsCompressorNode&&this.context instanceof AudioContext){
            window.track=new Map();
            window.meterSamples=[];
            const ctx=this.context,buf=ctx.createScriptProcessor(2048,2,2);
            window.recordBus=buf;
            window.captured=[];
            buf.onaudioprocess=event=>{
              const clip=event.inputBuffer;
              window.captured.push([clip.getChannelData(0).slice(),clip.getChannelData(1).slice()]);
            };
            real.call(this,buf);real.call(buf,destination);
          }
          return result;
        };
        const start=AudioBufferSourceNode.prototype.start;
        AudioBufferSourceNode.prototype.start=function(...args){
          if(window.track){
            const key=window.track.get(this.buffer)||'drums';
            (window.counts ||= {})[key]=1+(window.counts[key]||0);
          }
          return start.apply(this,args);
        };
    }""")
    page.goto((ROOT/('听风口琴-单文件版.html' if pack else 'index.html')).as_uri())
    page.wait_for_function('Wind.ready')
    def ev(code):return page.evaluate(code)
    def click(which):page.click(which)
    print('init',ev('[Wind.app.prefs.lead,Wind.app.prefs.backing,Wind.instruments.status(),document.querySelector("#mixLabel").textContent]'))
    assert ev('Wind.instruments.status().ok&&Wind.app.prefs.backing===55')
    ev("""()=>{
      const p=Wind.app.player,old=p.onTick;
      const ready=Wind.instruments.mixer;
      Wind.instruments.mixer=(...args)=>{
        const result=ready(...args);
        for(const [key,bank] of Object.entries(Wind.instruments.banks))
          for(const s of bank.values())track.set(s.buf,key);
        return result;
      };
      p.onTick=(i,b,c)=>{
        old(i,b,c);
        if(p.playing&&window.meterSamples)window.meterSamples.push([b,...p.meters.map(m=>m()),document.querySelector('#cue').textContent])
      };
    }""")
    click('#volume')
    click('#hearBreak')
    page.wait_for_function("document.querySelector('#cue').textContent==='间奏'",timeout=7000)
    page.wait_for_timeout(720)
    shot='live-band-pack' if pack else 'live-band'
    page.screenshot(path=str(OUT/(shot+'.png')))
    print('rest meter',ev("[Wind.app.player.beat,...Wind.app.player.meters.map(m=>m()),document.querySelector('#leadMeter').style.transform,document.querySelector('#bandMeter').style.transform]"))
    page.wait_for_function("Wind.app.player.beat>105",timeout=13000)
    click('#mixPlay')
    data=ev("""()=>{
      const ctx=Wind.sound.init();
      const a=new Int16Array(captured.length*2048*2);
      const length=captured.length*2048;
      captured.forEach(([l,r],k)=>{
        for(let j=0;j<2048;j++){
          const ix=(k*2048+j)*2;
          a[ix]=Math.round(32767*Math.max(-1,Math.min(l[j],1)));
          a[ix+1]=Math.round(32767*Math.max(-1,Math.min(r[j],1)));
        }
      });
      const raw=new Uint8Array(a.buffer);let content='';
      for(let j=0;j<raw.length;j+=20000)content+=String.fromCharCode(...raw.subarray(j,j+20000));
      return {rate:ctx.sampleRate,samples:btoa(content),activity:meterSamples,counts};
    }""")
    x=np.frombuffer(base64.b64decode(data.pop('samples')),dtype='<i2').reshape(-1,2).astype(float)/32768
    rate=data['rate']
    def db(v):return round(10*np.log10(np.mean(v**2)+1e-12),2)
    levels=[db(x[j:j+rate//4]) for j in range(rate//5,len(x)-rate//4,rate//4)]
    frames=data['activity']
    center=[(a,b)for beat,a,b,cue in frames if 97.4<beat<99.8 and cue=='间奏']
    print('browser',data['counts'],len(frames),'frames','seconds',len(x)/rate,'captured dB',db(x),'quietest .25s',min(levels))
    assert len(center)>12 and max(l for l,b in center)<.0001 and min(b for l,b in center)>.0015,center[:5]
    assert max(a for beat,a,b,cue in frames if 100.25<beat<104)>.01
    assert levels and min(levels)>-48 and max(levels)<-7,levels
    assert len(set(data['counts'])&{'reed','piano','strings','guitar','bass','drums'})==6
    x[-rate//3:]*=np.linspace(1,0,rate//3)[:,None]
    folder=OUT if pack and 'example' not in sys.argv else AUDIO
    with wave.open(str(folder/'天空之城-网页间奏实录.wav'),'wb')as f:
        f.setparams((2,2,rate,0,'NONE',''));f.writeframes(np.round(x*32767).astype('<i2').tobytes())
    (OUT/(shot+'.json')).write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    page.keyboard.press('Escape')
    page.fill('#query','小幸运');click('#songs .song')
    assert ev("Wind.app.song.id==='pop-330'")
    ev("Wind.app.player.seek(163,false);window.meterSamples=[];window.counts={}")
    click('#play');page.wait_for_timeout(3800);click('#play')
    print('jump to long gap',ev("[counts,meterSamples.length,Math.max(...meterSamples.map(x=>x[1])),Math.min(...meterSamples.slice(10).map(x=>x[2]))]"))
    assert ev("counts.piano>0&&counts.strings>0&&!counts.reed&&meterSamples.length>40&&meterSamples.slice(12).every(x=>x[2]>.0005)")
    assert not errors,errors
    browser.close()
