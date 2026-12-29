"""Check the RMS and peaks of the actual stereo band in every introduction and
2+ beat rest. Render bounded batches, save progress and resume interrupted runs."""
import sys,json,time,os
from concurrent.futures import ThreadPoolExecutor
from browser_lab import lab,OUT
intros='intros' in sys.argv
render="""async ([i,count,intros,only])=>{
          const w=Wind,rows=[];
          let music=[],parts=[],time=0;
          const render=async()=>{
            if(!music.length)return;
            const buf=await w.bounce.render({end:time,sequence:[]},music,{lead:0,bpm:60,backing:55,volume:62,includeIntro:false});
            const left=buf.getChannelData(0),right=buf.getChannelData(1);
            for(const p of parts){
              const a=Math.round(p.t*24000),b=Math.round((p.t+p.seconds)*24000);
              const n=Math.max(1,Math.floor((b-a)/9600));
              let low=100,where=0,peak=0,loud=0;
              for(let k=0;k<n;k++){
                const from=a+Math.round(k*(b-a)/n),to=a+Math.round((k+1)*(b-a)/n);
                let energy=0;
                for(let j=from;j<to;j++){
                  const l=left[j],r=right[j];
                  peak=Math.max(peak,Math.abs(l),Math.abs(r));
                  energy+=(l*l+r*r)*.5;
                }
                const amp=10*Math.log10(energy/(to-from)+1e-14);
                if(amp<low){low=amp;where=(from-a)/24000;}
                loud+=energy;
              }
              rows.push([p.id,p.tag,+p.beat.toFixed(4),+p.seconds.toFixed(3),+low.toFixed(2),+where.toFixed(3),+peak.toFixed(4),+(10*Math.log10(loud/(b-a)+1e-14)).toFixed(2)]);
            }
            music=[];parts=[];time=0;
          };
          for(const song of w.library.slice(i,i+count)){
            if(only&&!only.includes(song.id))continue;
            const opts={song,root:song.root,bpm:song.bpm,meter:song.meter,pickup:song.pickup,repeat:song.repeat,gentle:song.id==='sky'};
            const ns=w.arrange(w.parse(song.src,song.root,song.meter),0);
            const plan=w.sound.timeline(ns,opts),track=w.ensemble.arrange(ns,opts,plan);
            const clock=plan.clock;
            const intervals=intros?[]:plan.breaks.filter(r=>r.end-r.start>=1.999);
            if(plan.intro)intervals.unshift({start:-plan.intro.beats,end:0,kind:'引子'});
            if(!intervals.length)intervals.push({start:0,end:Math.min(1,plan.end),kind:'首拍'});
            for(const r of intervals){
              if(time>(intros?25:125))await render();
              const onset=r.start<0?r.start:Math.max(0,clock.beat(clock.at(r.start)-5));
              const duration=clock.at(r.end)-clock.at(onset);
              for(const e of r.start<0?plan.intro.events:track){
                if(e.beat>=r.end)break;
                if(e.beat+e.len<=onset||e.voice==='drums'&&e.beat<onset)continue;
                const beat=Math.max(e.beat,onset),len=clock.at(Math.min(r.end,e.beat+e.len))-clock.at(beat);
                if(len>.003)music.push({...e,beat:time+clock.at(beat)-clock.at(onset),len});
              }
              parts.push({id:song.id,tag:r.kind,beat:r.start,t:time+clock.at(r.start)-clock.at(onset),seconds:clock.at(r.end)-clock.at(r.start)});
              time+=duration+1;
            }
          }
          await render();
          return rows
        }"""
BLOCK=25
prefix='intro' if intros else 'band'
cache=OUT/(prefix+'-batches')
cache.mkdir(exist_ok=True)
dest=OUT/(prefix+'-coverage.json')
workers=max(1,min(3 if intros else 4,(os.cpu_count() or 2)//4))
start=time.monotonic()
with lab() as page:
    songs=page.evaluate('Wind.library.map(s=>s.id)')
def write(path,rows):
    partial=path.with_suffix('.part')
    partial.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
    partial.replace(path)
if 'changed' in sys.argv:
    # For the joined scores and the changes to triple-meter accompaniment,
    # rerender whole songs' windows. Other scores use the last complete audit.
    assert not intros
    before=json.loads((OUT/'arrangement-prior.json').read_text('utf8'))
    after=json.loads((OUT/'arrangement-current.json').read_text('utf8'))
    assert after.keys()==before.keys()==set(songs)
    previous=json.loads(dest.read_text('utf8'))
    fresh={k for k in songs if before[k]!=after[k]}
    fresh.update(set(songs)-{r[0] for r in previous})
    fresh.update(('song-love-story','pop-330','song-lemon'))
    with lab() as page:
        updated=page.evaluate(render,[0,len(songs),False,sorted(fresh)])
    assert {r[0] for r in updated}==fresh
    records=[r for r in previous if r[0] in after and r[0] not in fresh]+updated
    order={s:i for i,s in enumerate(songs)}
    records.sort(key=lambda r:order[r[0]])
    assert {r[0] for r in records}==set(songs)
    assert min(r[4] for r in records)>-48 and max(r[6] for r in records)<.9
    write(OUT/'band-coverage-current.json',records)
    print('Fresh songs',len(fresh),'intervals',len(updated),'all',len(records),'quietest',min(records,key=lambda r:r[4]),'peak',max(r[6] for r in records))
    sys.exit(0)
def saved(i):
    return cache/('%04d.json'%i)
def good(rows,i):
    return set(x[0] for x in rows)==set(songs[i:i+BLOCK])
resume='resume' in sys.argv
if resume and dest.exists():
    records=json.loads(dest.read_text(encoding='utf8'))
    for i in range(0,len(songs),BLOCK):
        ids=set(songs[i:i+BLOCK])
        rows=[r for r in records if r[0] in ids]
        if good(rows,i) and not saved(i).exists():write(saved(i),rows)
def batch(worker):
    with lab() as page:
        for i in range(worker*BLOCK,len(songs),BLOCK*workers):
            path=saved(i)
            if resume and path.is_file() and good(json.loads(path.read_text(encoding='utf8')),i):continue
            rows=page.evaluate(render,[i,BLOCK,intros])
            assert good(rows,i),i
            write(path,rows)
            if (i//(BLOCK*workers))%2==0:
                print(i,len(rows),'quietest',min(rows,key=lambda r:r[4]),'elapsed',round(time.monotonic()-start),flush=True)
            if hasattr(page,'request_gc'):page.request_gc()
with ThreadPoolExecutor(max_workers=workers)as pool:
    list(pool.map(batch,range(workers)))
records=[]
for i in range(0,len(songs),BLOCK):
    rows=json.loads(saved(i).read_text(encoding='utf8'))
    assert good(rows,i)
    records.extend(rows)
write(dest,records)
print('total',len(records),'songs',len(set(r[0] for r in records)),'quietest',sorted(records,key=lambda x:x[4])[:6],'peak',max(r[6]for r in records))
assert len(set(r[0] for r in records))==len(songs)
assert min(r[4] for r in records)>-48 and max(r[6] for r in records)<.9
