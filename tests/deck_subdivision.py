"""Compare written adjacent onsets to original decimal scores, including ties."""
from browser_lab import lab
from build_full_world import delta_data,delta_pick
import numpy as np

with lab() as page:
    for k,(slug,_,_,_) in delta_pick.items():
        original,notes=delta_data(k)
        sid='song-'+slug
        row=page.evaluate("""id=>{
          const W=Wind, a=W.app;
          a.selectSong(id,false);
          const seq=a.player.plan.sequence.filter(x=>!x.continued && x.n.m!=null);
          return {id:a.song.id, bpm:a.song.bpm, on:seq.map(x=>x.beat),pitch:seq.map(x=>x.n.m)};
        }""",sid)
        on=np.array(row['on'])
        assert row['id']==sid and len(notes)==len(on)
        assert row['bpm']==(131 if k==30 else original['bpm'])
        assert len(set(m-p for (_,_,m),p in zip(notes,row['pitch'])))==1
        ioi=np.diff([a for a,b,m in notes])
        actual=np.diff(on)
        eps=np.abs(actual-ioi)
        assert max(eps)<(.028 if k==18 else .008),(sid,max(eps))
        triplets=0
        for unit in (1/6,1/3,2/3):
            mask=abs(ioi-unit)<.001
            assert np.all(abs(actual[mask]-unit)<1e-6),sid
            triplets+=int(mask.sum())
        if k in (13,50):assert triplets>=42
        print(sid,'attacks',len(notes),'triplet intervals',triplets)
    assert page.evaluate("""()=>{
      const W=Wind,old='hook-yvmrlvdVxOW';
      const obj=W.upgradeCatalog({last:old,fav:[old,'song-bluebird'],history:{},sessions:{}});
      return obj.last==='song-bluebird'&&obj.fav.length===1&&obj.fav[0]===obj.last;
    }""")
