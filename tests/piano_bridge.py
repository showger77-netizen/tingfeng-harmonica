"""Check the written bridge, including transposition, a loop cut, and WAV delivery."""
import json,wave
import numpy as np
from browser_lab import lab,OUT,ROOT
with lab() as page:
    stats=page.evaluate("""()=>{
      const w=Wind,a=w.app;
      a.selectSong('song-haojiubujian',false);
      const s=a.song,p=a.player,ns=a.notes;
      for (const shift of [0,2,-2]){
        const opts={...p.opts,shift,root:s.root+shift};
        const n=w.arrange(w.parse(s.src,s.root,s.meter),shift);
        const plan=w.sound.timeline(n,opts), score=w.ensemble.arrange(n,opts,plan);
        const piano=score.filter(x=>x.bridge);
        if(piano.length!==17||piano.some((x,i)=>x.m!==s.pianoBridge[i][2]+shift))throw Error('piano transposition');
        if(plan.sequence.some(x=>x.n.m!==null&&x.beat>=135.75&&x.beat<152.5))throw Error('lead plays in rest');
        const ab={...opts,a:n.findIndex(x=>x.beat===136),b:n.findLastIndex(x=>x.beat<152)};
        const cut=w.sound.timeline(n,ab);
        const loop=w.ensemble.arrange(n,ab,cut).filter(x=>x.bridge);
        if(loop.length!==16||loop[0].beat!==0||loop.at(-1).beat!==15)throw Error('loop cut');
      }
      const c=p.plan.clock,intro=-c.at(-p.plan.intro.beats);
      return {from:intro+c.at(135.75),to:intro+c.at(152.5),length:intro+c.total+.8};
    }""")
    page.click('#output')
    with page.expect_download(timeout=120000) as dl:page.click('#saveBacking')
    out=ROOT/'output'/'audio'
    out.mkdir(parents=True,exist_ok=True)
    path=out/'好久不见-伴奏.wav'
    dl.value.save_as(path)
    with wave.open(str(path),'rb') as f:
        rate=f.getframerate()
        assert rate==24000 and f.getnchannels()==2
        assert abs(f.getnframes()/rate-stats['length'])<.001
        f.setpos(round(stats['from']*rate))
        data=np.frombuffer(f.readframes(round((stats['to']-stats['from'])*rate)),dtype='<i2').astype(float)/32768
    levels=[float(10*np.log10(np.mean(x**2)+1e-14)) for x in np.array_split(data,32)]
    assert min(levels)>-45 and max(abs(data))<.95
    stats.update(minDb=min(levels),maxDb=max(levels))
    print(stats)
    (OUT/'piano-bridge.json').write_text(json.dumps(stats,indent=2),'utf8')
