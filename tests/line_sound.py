"""Check the rendered, solo harmonica between onsets, with no band masking dropouts."""
import json, sys
from browser_lab import lab, OUT
import numpy as np

label='before' if 'before' in sys.argv else 'after'
ids=['pop-330','pop-516','pop-274','pop-170','pop-220','pop-761','song-qinghuaci','song-haojiubujian','song-houlai','song-fukua','sky','always','free']
with lab() as page:
    report={}
    for song in ids:
        data=page.evaluate("""async id=>{
          const W=Wind,p=W.app.player;
          W.app.selectSong(id,false);
          if(W.app.song.id!==id)throw Error('missing '+id);
          const opts={...p.opts,lead:88,backing:0,volume:62,includeIntro:false,sound:'reed',expressive:true};
          const plan=p.plan,seq=plan.sequence;
          const duration=id==='pop-330'?300:60;
          const buffer=await W.bounce.render(plan,[],opts,duration);
          const a=buffer.getChannelData(0),b=buffer.getChannelData(1),energy=[];
          for(let i=0;i<a.length;i+=24){
            let sum=0;for(let j=i;j<Math.min(i+24,a.length);j++)sum+=a[j]*a[j]+b[j]*b[j];
            energy.push(Math.round(100*Math.log10(sum/48+1e-14)));
          }
          const notes=[];
          for(const [i,s] of seq.entries())if(s.n.m!=null&&!s.continued&&s.time<buffer.duration-.07){
            const style=W.instruments.expression(seq,i,opts.gentle);
            notes.push({at:s.playTime??s.time,dur:s.playSeconds??s.seconds,m:s.n.m,bar:s.n.measure,begin:style.begin,exit:style.exit});
          }
          return {energy,notes,duration:buffer.duration};
        }""",song)
        notes=data['notes']
        power=10**(np.asarray(data['energy'])/100)
        rms=np.convolve(power,np.ones(5)/5,mode='same')
        stats=[]
        for i,(x,y) in enumerate(zip(notes,notes[1:])):
            a,b=round(x['at']*1000),round(y['at']*1000)
            if b-a<90:continue
            gap=b-a-1000*x['dur']
            left=rms[max(a+10,b-100):b-30];right=rms[b+18:b+60]
            if len(left)<10 or len(right)<10:continue
            reference=np.sqrt(np.median(left)*np.median(right))
            area=rms[b-60:b+42]
            below=area<reference*.0630957 # 12 dB below nearby level
            runs=np.flatnonzero(np.diff(np.r_[0,below,0])).reshape(-1,2)
            dip=max((end-start for start,end in runs if start<70 and end>33),default=0)
            stats.append(dict(idx=i,bar=x['bar'],at=x['at'],gap=round(gap),exit=x['exit'],ioi=b-a,
                              dip=int(dip),db=round(float(10*np.log10(max(reference,1e-14))),2)))
        def summary(seq):
            return [len(seq),round(float(np.median(seq)),1),round(float(np.percentile(seq,95)),1),int(max(seq))] if seq else []
        groups={key:summary([x['dip'] for x in stats if abs(x['gap'])<=2 and (key=='all' or x['exit']==key)]) for key in ['all','tongue','breath','link','leap']}
        groups['audibleBreaks']=sum(x['gap']>=180 for x in stats)
        groups['restsMs']=sum(max(0,x['gap']) for x in stats)
        print(song,groups,flush=True)
        report[song]=dict(stats=groups,notes=notes,transitions=stats)
        if label=='after':
            assert max(data['energy'])<0 and np.percentile(data['energy'],80)>-480
            assert all(y['at']-x['at']>=x['dur']-.001 for x,y in zip(notes,notes[1:]))
    (OUT/f'line-sound-{label}.json').write_text(json.dumps(report,ensure_ascii=False),'utf8')
