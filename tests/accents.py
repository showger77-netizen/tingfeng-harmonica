"""Measure real note onsets and body loudness in equal-pitch, equal-length bars."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys,json
sys.stdout.reconfigure(encoding='utf8')
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright() as api:
    exe=next((x for x in [r'C:\Program Files\Google\Chrome\Application\chrome.exe',r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',api.chromium.executable_path]if Path(x).is_file()),None)
    b=api.chromium.launch(headless=True,executable_path=exe)
    p=b.new_page()
    p.context.set_offline(True)
    p.goto((ROOT/('听风口琴-单文件版.html' if 'pack' in sys.argv else 'index.html')).as_uri())
    p.wait_for_function('Wind.ready')
    data=p.evaluate("""async()=>{
      const W=Wind,results={};
      for(const [meter,bar]of [['4/4','1 1 1 1'],['3/4','1 1 1'],['6/8','1/ 1/ 1/ 1/ 1/ 1/'],['2/4','1 1'],['12/8',('1/ ').repeat(12)]]){
        const result=results[meter]={};
        for(const mode of ['lead','mix','plain','band']){
          const opts={...W.app.player.opts,includeIntro:false,meter,pickup:false,song:{},root:72,bpm:96,volume:62,
            expressive:mode!=='plain',lead:mode==='band'?0:88,backing:mode==='mix'||mode==='band'?55:0};
          const ns=W.arrange(W.parse((bar+' | ').repeat(10),72,meter),0);
          const plan=W.sound.timeline(ns,opts);
          const part=W.ensemble.arrange(ns,opts,plan);
          const buf=await W.bounce.render(plan,part,opts);
          const data=buf.getChannelData(0),alt=buf.getChannelData(1);
          const stats=[];
          for(const s of plan.sequence){
            if(s.n.measure===1||s.n.measure===10)continue;
            const id=Math.round(s.n.local/ns[0].len);
            const t0=s.playTime??s.time,dur=s.playSeconds??s.seconds;
            const from=Math.round(24000*t0),to=from+Math.round(24000*dur);
            let sum=0,start=0;
            for(let j=from;j<to;j++){
              const power=(data[j]**2+alt[j]**2)*.5;sum+=power;if(j<from+2880)start+=power
            }
            (stats[id]??=[]).push([sum/(to-from),start/2880]);
          }
          const db=x=>+(10*Math.log10(x)).toFixed(2);
          const mean=(s,k)=>db(s.reduce((a,b)=>a+b[k],0)/s.length);
          const perBeat=stats.map(s=>mean(s,0));
          result[mode]={perBeat,attack:stats.map(s=>mean(s,1)),strongWeak:+(perBeat[0]-perBeat[1]).toFixed(2),
             perBar:stats[0].map(([x],i)=>+(db(x)-db(stats[1][i][0])).toFixed(2))};
        }
      }
      return results;
    }""")
    b.close()
    before='before' in sys.argv
    (ROOT/'tests/results'/('before-accent.json' if before else 'after-accent.json')).write_text(json.dumps(data,indent=2),encoding='utf8')
    for key,v in data.items():
        print(key,'solo dB',v['lead']['perBeat'],'strong-weak',v['lead']['strongWeak'],'per bar',v['lead']['perBar'],'mix dB',v['mix']['perBeat'],'band',v['band']['perBeat'],flush=True)
    if not before:
        for key,v in data.items():
            assert 2.9<=v['lead']['strongWeak']<=6.7 and v['mix']['strongWeak']>=2.25,(key,v)
            assert min(v['lead']['perBar'])>1.4 and abs(v['plain']['strongWeak'])<.6,(key,v)
            if key in ('4/4','6/8','12/8'):
                lev=v['lead']['perBeat'];mid=len(lev)//2
                assert lev[0]>lev[mid]+.6 and lev[mid]>lev[1]+1.1,(key,v)
