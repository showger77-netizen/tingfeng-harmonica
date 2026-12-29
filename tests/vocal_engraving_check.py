"""Compare the file a player actually opens to the unabridged fine-grid lead."""
import base64,json
import numpy as np
from browser_lab import lab,OUT
from mandarin_editions import add_songs, _SC_CANDIDATES
from build_full_world import standardized,clock,adapt,bounds,fit,score

def run(page):
    report=[]
    def compare(slug,name,artist,lang,notes,knots,*_,grid=8,readable=False,**kwargs):
        if not readable:return
        sid='song-'+slug
        raw=standardized(notes,knots,grid)
        shift=fit([n[2] for n in raw])
        assert len(notes)==len(raw) and raw[0][0]==0
        line=clock(knots,0,raw[-1][1]/grid)
        at=lambda tick:bounds(line,tick/grid)
        old,data,_=adapt([(x,y,m+shift) for x,y,m,t in raw],line,grid,sid,60,4,0,
                         [bounds(knots,t) for x,y,m,t in raw])
        offsets=np.frombuffer(base64.b64decode(data),dtype=np.int8).astype(float)*.002 if data else np.zeros(len(old)*2)
        on=np.array([at(x)for x,y,m in old])+offsets[::2]
        off=np.array([at(y)for x,y,m in old])+offsets[1::2]
        rests=[]
        for i,(x,y,m) in enumerate(old[:-1]):
            if y==old[i+1][0]:off[i]=on[i+1]
            else:rests.append(i)
        fresh=page.evaluate("""id=>{
          const a=Wind.app; a.selectSong(id,false);
          const p=a.player.plan, seq=p.sequence.filter(x=>x.n.m!=null&&!x.continued);
          return {id:a.song.id,total:p.clock.total,printed:a.notes.length,
                  rests:seq.flatMap((x,i)=>seq[i+1]&&seq[i+1].beat-x.beat-x.dur>1e-5?[i]:[]),
                  attacks:seq.map(x=>[x.n.m,x.playTime??x.time,x.playSeconds??x.seconds])}
        }""",sid)
        assert fresh['id']==sid and abs(fresh['total']-at(old[-1][1]))<1e-6
        assert fresh['rests']==rests,sid
        m,t,d=np.array(fresh['attacks']).T
        assert list(m)==[n[2] for n in old],sid
        assert (d>0).all() and (t[1:]-t[:-1]>=d[:-1]-1e-6).all(),sid
        assert max(abs(t-on))<.04 and max(abs(t+d-off))<.04,sid
        count=len(score(old,60,4,grid)[1])
        assert fresh['printed']<count*.8
        report.append(dict(title=name,attacks=len(t),before=count,after=fresh['printed'],rests=len(rests),
          maxMs=round(float(max(abs(t-on))*1000),2),below70Before=int(sum(off-on<.07)),below70After=int(sum(d<.07))))
    add_songs(compare)
    assert len(report)==len(_SC_CANDIDATES)
    (OUT/'vocal-engraving.json').write_text(json.dumps(report,ensure_ascii=False,indent=1),'utf8')
    print({k:sum(x[k]for x in report)for k in ['attacks','before','after','rests','below70Before','below70After']})
    print('Maximum start delta in ms',max(x['maxMs']for x in report))

if __name__=='__main__':
    with lab() as page:run(page)
