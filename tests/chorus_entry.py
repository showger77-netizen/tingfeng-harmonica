"""Check the final chorus entry against local phrase timings, without playback."""
from browser_lab import lab, OUT
import json,re
with lab() as page:
    report=page.evaluate("""()=>{
        const W=Wind,s=W.library.find(s=>s.id==='song-perfect');
        const ns=W.arrange(W.parse(s.src,s.root,s.meter),0);
        const o={song:s,bpm:s.bpm,root:s.root,meter:s.meter,pickup:s.pickup};
        const p=W.sound.timeline(ns,o),part=W.ensemble.arrange(ns,o,p);
        const voice=p.sequence.filter(n=>n.n.m!=null&&!n.continued);
        const i=voice.findIndex(n=>n.time>196),entry=voice[i],prev=voice[i-1];
        const second=voice.find(n=>n.time>157);
        let end=prev.beat+prev.dur,gap=0;
        for(const e of part){
          if(e.beat>=entry.beat)break;
          if(e.beat+e.len<=end)continue;
          gap=Math.max(gap,e.beat-end);end=e.beat+e.len;
        }
        return {count:voice.length,bpm:s.bpm,delta:entry.time-second.time,
          gap:Math.max(gap,entry.beat-end),issues:W.report(ns,s.meter).length};
    }""")
print(report)
assert report['count']==383 and report['bpm']==95 and report['gap']<.001 and not report['issues']
refs=json.loads((OUT/'ref-song-perfect.json').read_text('utf8'))
for i in [1,14]:
    lines=refs[i]['syncedLyrics'].splitlines()
    stamps=[int(m)*60+float(s) for m,s in re.findall(r'\[(\d+):([\d.]+)\]',refs[i]['syncedLyrics'])]
    matches=[t for t,l in zip(stamps,lines) if l.split(']')[-1].strip()==lines[10].split(']')[-1].strip()]
    assert len(matches)==3 and abs(matches[-1]-matches[-2]-report['delta'])<.25,matches
