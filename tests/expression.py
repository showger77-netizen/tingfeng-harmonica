"""Check shape on the stereo output, then inspect every phrase for valid dynamics."""
from catalog_manifest import verify_catalog
from browser_lab import lab,OUT
import json,sys
with lab() as page:
    data=page.evaluate("""async()=>{
      const w=Wind,db=x=>10*Math.log10(x+1e-14);
      function noteStats(buffer,sec0,sec1){
        const a=buffer.getChannelData(0),b=buffer.getChannelData(1);
        const l=Math.floor(sec0*buffer.sampleRate),r=Math.round(sec1*buffer.sampleRate);
        let energy=0,peak=0;
        for(let i=l;i<r;i++){energy+=(a[i]**2+b[i]**2)/2;peak=Math.max(peak,Math.abs(a[i]),Math.abs(b[i]));}
        return +(db(energy/(r-l))).toFixed(2);
      }
      async function performance(src,velocities,bpm=80,expressive=true,sound='reed'){
        const opts={bpm,root:72,meter:'4/4',song:{velocities,user:true},expressive,sound,backing:0,lead:88,volume:62};
        const notes=w.arrange(w.parse(src,72,'4/4'),0);
        const plan=w.sound.timeline(notes,opts);
        const buf=await w.bounce.render(plan,[],opts),sec=60/bpm;
        const results=[];
        for(const [i,x] of plan.sequence.entries()){
          if(x.n.m==null||x.continued)continue;
          const s=w.instruments.expression(plan.sequence,i);
          const a=x.playTime??x.time??x.beat*sec,l=x.playSeconds??x.seconds??x.dur*sec;
          results.push({m:x.n.m,role:x.phrase.role,label:x.emphasis.name,entry:s.entry,
            start:+a.toFixed(4),seconds:+l.toFixed(4),p:x.phrase.number,db:+x.phrase.db.toFixed(3),
            vib:+x.phrase.vibrato.toFixed(2),power:noteStats(buf,a,a+l),
            middle:noteStats(buf,a+.32*l,a+.55*l),late:noteStats(buf,a+.83*l,a+.92*l)});
        }
        return results;
      }
      const ending='1 2 3 4 | 5 4 3 2 | 1:3 0 | 3:4';
      const result={};
      for(const name of ['reed','bright']){
        result[name]=await performance(ending,null,80,true,name);
        result[name+'Plain']=await performance(ending,null,80,false,name);
      }
      const seq='1 1 1 1 | 1 1 1 1';
      result.soft=await performance(seq,Array(8).fill(44));
      result.loud=await performance(seq,Array(8).fill(110));
      result.mixed=await performance(seq,[44,110,44,110,44,110,44,110]);
      result.moves=await performance('1/ #1/ 1 3 3 | 2:2~ 2 0');
      result.quick=await performance('1/ 2/ 3/ 4/ 5/ 6/ 5/ 4/',null,185);
      const info={songs:0,attacks:0,phrases:0,finish:0,swells:0,vibrato:0,plain:0,peak:0,notes:0,errors:[]};
      for(const song of w.library){
        const notes=w.arrange(w.parse(song.src,song.root,song.meter),0);
        const plan=w.sound.timeline(notes,{...song,song});
        info.songs++;
        for(const [i,s]of plan.sequence.entries()){
          if(s.n.m===null||s.continued)continue;
          info.attacks++;
          const style=w.instruments.expression(plan.sequence,i,song.id==='sky'),p=s.phrase;
          const sec=s.playSeconds??s.seconds,dur=w.instruments.durationFor(sec,style);
          if(!(Number.isFinite(dur+style.strength+p.db+p.vibrato)&&p.vibrato>=0&&p.vibrato<=1&&
             style.strength>=.43&&style.strength<=1.78&&dur<=sec+.029&&dur>0&&(sec>=.58||p.vibrato===0)))
             info.errors.push([song.id,i]);
          if(p.begin)info.phrases++;
          if(p.finish)info.finish++;
          if(p.forward)info.swells++;
          if(p.peak)info.peak++;
          if(p.vibrato>.3)info.vibrato++;else info.plain++;
          info.notes++;
        }
      }
      result.coverage=info;
      return result;
    }""")
    print('Score coverage',data['coverage'],flush=True)
    (OUT/'expression.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
    c=data['coverage']
    assert c['songs']==verify_catalog(page) and not c['errors'] and c['phrases']==c['finish']
    assert 0<c['vibrato']<c['plain'] and c['peak'] and c['swells']
    for bank in ['reed','bright']:
        assert [v['start']for v in data[bank]]==[v['start']for v in data[bank+'Plain']]
        assert len({v['p']for v in data[bank]})==2
        for row,flat in zip(data[bank][-2:],data[bank+'Plain'][-2:]):
            fade=row['late']-row['middle']
            print(bank,'final',row['seconds'],'sec',row['middle'],'to',row['late'],'dB, change',round(fade,2),'dB')
            assert fade<-4 and fade<flat['late']-flat['middle']-3
    level=lambda rows:sum(r['power']for r in rows)/len(rows)
    diff=level(data['loud'])-level(data['soft'])
    off=level(data['mixed'][1::2])-level(data['mixed'][::2])
    print('Written pp to ff',round(diff,2),'dB, authored loud offbeats over soft downbeats',round(off,2),'dB')
    assert diff>5 and off>3
    assert [x['entry']for x in data['moves']]==['open','slide','slide','link','tongue','breath']
    assert not any(x['vib']for x in data['quick'])
