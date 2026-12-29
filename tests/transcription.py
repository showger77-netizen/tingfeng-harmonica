"""Listen to known performances as PCM only. No title or embedded score is passed.
Use 'baseline' for the prior release, 'wide' for additional musical examples.
"""
from browser_lab import lab, OUT
import json,sys

setup=r"""()=>{
 const W=Wind,rate=22050,TAU=2*Math.PI;
 const synth=({notes,seconds,vol=.36,breakSec=.023,bpm=108,mix=0,wobble=12,offset=.21,drift=0})=>{
   let seed=99590;
   const rand=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
   const a=new Float32Array(Math.ceil((seconds+.18+offset)*rate));
   const tone=(m,start,dur,g,variation=0,attack=.024,fade=.027)=>{
     const f=440*2**((m-69)/12),speed=5+rand()*.7;
     let phase=0;
     for(let j=Math.round(start*rate),count=0;j<a.length&&count<dur*rate;j++,count++){
       const t=count/rate;
       const envelope=Math.min(1,t/attack,Math.max(0,dur-t)/fade);
       const pitch=f*2**((variation*Math.sin(TAU*speed*t)*Math.min(1,t*8)-variation*.2*Math.exp(-t/.033))/1200);
       phase+=TAU*pitch/rate;
       a[j]+=g*envelope*(.78*Math.sin(phase)+.185*Math.sin(phase*2)+.06*Math.sin(phase*3))*(1+.055*Math.sin(TAU*3.4*t));
     }
   };
   for(const {m,t,len}of notes){
     const jitter=drift*(rand()-.5)*2;
     tone(m,offset+t+jitter,Math.max(.055,len-breakSec-jitter),vol*(.8+rand()*.4),wobble);
   }
   if(mix){
     for(let i=0;i*120/bpm<seconds;i++){
       const start=i*120/bpm;
       const bass=[43,48,41,45][i%4];
       tone(bass,start,100/bpm,mix*.55,0,.015,.075);
       for(let j=0;j<4&&start+j*30/bpm<seconds;j++)
         tone(bass+[12,19,24,19][j],start+j*30/bpm,29/bpm,mix*.45,0,.008,.14);
     }
   }
   for(let i=0;i<a.length;i++)a[i]+=(rand()-.5)*vol*.005;
   return a;
 };
 const distance=(a,b,equal)=>{
   let row=Array.from({length:b.length+1},(_,i)=>i);
   for(let i=0;i<a.length;i++){
     const next=[i+1];
     for(let j=0;j<b.length;j++)next.push(Math.min(row[j+1]+1,next[j]+1,row[j]+(equal(a[i],b[j])?0:1)));
     row=next;
   }
   return row.at(-1);
 };
 window.caseAudio=async opt=>{
   const {id,src,meter='4/4',bpm=108,root=60,mode='solo',division=4,timbre='wave',backing=0}=opt;
   const sec=60/bpm;
   const ns=W.arrange(W.parse(src,root,meter),0),params={root,meter,bpm,song:{},lead:88,backing,
     expressive:true,volume:62,sound:timbre,includeIntro:false};
   const plan=W.sound.timeline(ns,params);
   const events=p=>p.sequence.filter(x=>x.n.m!==null&&!x.continued).map(x=>({m:x.n.m,t:sec*x.beat,len:x.dur*sec}));
   const expected=events(plan),seconds=plan.end*sec;
   let pcm;
   if(timbre==='wave')pcm=synth({notes:expected,seconds,bpm,...opt});
   else {
     const parts=backing?W.ensemble.arrange(ns,params,plan):[];
     const buf=await W.bounce.render(plan,parts,params);
     const file=new Blob([W.bounce.wave(buf)],{type:'audio/wav'});
     pcm=await W.audio.decode(file);
   }
   let t0=performance.now(),progress=[];
   window.lastPCM=pcm;
   let res;
   try{res=await W.audio.transcribe(pcm,{mode,meter,division,progress:v=>progress.push(v)});}
   catch(e){return {id,error:e.message,expected:expected.length,pitchEdits:expected.length,notationEdits:expected.length};}
   const ms=Math.round(performance.now()-t0),out=W.audio.quantize(res.notes,bpm,meter,division);
   const back=W.parse(out.text,60,meter),raw=events(W.sound.timeline(back,params));
   const got=res.notes.map(n=>n.m),pitch=expected.map(n=>n.m);
   const pitchEdits=distance(pitch,got,(a,b)=>a===b);
   const notationEdits=distance(expected,raw,(a,b)=>a.m===b.m-out.shift&&Math.abs(a.t-b.t)<.001&&Math.abs(a.len-b.len)<.001);
   const automatic=W.parse(res.text,60,meter);
   const autoEdits=distance(expected,events(W.sound.timeline(automatic,params)),
     (a,b)=>a.m===b.m-res.shift&&Math.abs(a.t-b.t)<.001&&Math.abs(a.len-b.len)<.001);
   const checks=(output)=>{
     const parsed=W.parse(output.text,60,output.meter||meter);
     const ranges=output.ranges;
     if(!ranges||ranges.length!==parsed.length)return false;
     let index=0;
     const exact=(a,b)=>Math.abs(a-b)<.0001;
     const aligned=ranges.every(([a,b],j)=>{
       if(!Number.isFinite(a+b)||a<0||a>=b||b>pcm.length/rate+.001||(j&&a<ranges[j-1][1]-.0001))return false;
       const cell=parsed[j],event=res.notes[index];
       if(cell.m===null)return index>0&&event&&a>=res.notes[index-1].end-.0001&&b<=event.start+.0001;
       if(!event||cell.m!==event.m+output.shift)return false;
       if(!exact(a,cell.hold?ranges[j-1][1]:event.start))return false;
       if(cell.tie)return b<event.end;
       index++;
       return exact(b,event.end);
     });
     return aligned&&index===res.notes.length;
   };
   const fmt=n=>+n.toFixed(3);
   const revised=W.audio.quantize(res.notes,bpm*.93,'3/4',3);
   return {id,expected:pitch.length,detected:got.length,bpm,estimate:res.bpm,ms,shift:out.shift,
     ranges:checks(res)&&checks(out)&&checks({...revised,meter:'3/4'}),pitchEdits,notationEdits,autoEdits,text:out.text,got,pitch,
     timing:res.notes.map(n=>[n.m,fmt(n.start),fmt(n.end),fmt(n.confidence)]),
     monotonic:progress.at(-1)===1&&progress.every((x,i)=>!i||x>=progress[i-1])};
 };
}"""
base="1 2/ #2/ 3 5 | 5/ 4/ 3/ 2/ 1:2 | 3/ 3/ #4 5 0 | 6 5 4 1"
pairs="1/ 1/ 1/ 1/ 2/ 2/ 2/ 2/ | 3/ 3/ 3/ 3/ 4/ 4/ 4/ 4/ | 5 5 5 5"
mixed="3 3/ 4/ 5 5 | 1' 7/ 6/ 5:2 | 5/ 6/ 5 3 2 | 0 1 1 1"
cases=[
    dict(id='solo-eighth',src=base),
    dict(id='soft-humming',src=base,vol=.028,root=48,wobble=33,bpm=92,drift=.012),
    dict(id='solo-vibrato',src=mixed,wobble=57,bpm=112),
    dict(id='solo-attacks',src=pairs,breakSec=.015,bpm=136),
    dict(id='same-fast',src=pairs,breakSec=.008,bpm=158),
    dict(id='upper-register',src="3 4 5 6 | 7 1' #1' 1' | 7 6 5 4",root=84),
    dict(id='triplets',src='1:1/3 2:1/3 3:1/3 4 5:2 | 3:2/3 4:2/3 5:2/3 1 1',division=3,bpm=112),
    dict(id='breath-rests',src='1 0/ 1/ 2:2~ | 2 0 0 0 | 3 4 5 6 | 6 6 6 1',bpm=84),
    dict(id='sample-solo',src=base,timbre='reed'),
    dict(id='sample-fast',src=pairs,timbre='bright',bpm=150),
    dict(id='sample-held',src="1:3 2 | 3:4~ | 3:2 0 5 | 4 3 2 1",timbre='reed',bpm=76),
    dict(id='mix-lead',src=mixed,mode='mix',root=67,mix=.23),
    dict(id='high-lead',src=mixed,mode='high',root=65,mix=.29),
    dict(id='lower-voice',src=base,mode='low',root=53,mix=.13),
    dict(id='mix-repeated',src=pairs,mode='mix',root=67,mix=.16,bpm=126),
    dict(id='sample-mix',src=mixed,timbre='reed',mode='mix',root=65,backing=55),
    dict(id='sample-high',src=base,timbre='bright',mode='high',root=72,backing=62),
]
if 'wide' in sys.argv:
    for i,(mode,root,bpm,timbre) in enumerate([('solo',60,79,'reed'),('solo',73,85,'bright'),
          ('mix',65,76,'reed'),('mix',72,110,'reed'),('high',70,100,'bright'),('low',60,90,'bright')]):
        cases.append(dict(id='phrase-'+str(i),mode=mode,root=root,bpm=bpm,timbre=timbre,
            src='6/ 7/ 1\'. 7/ 1\' | 3\':2 2\' 2\' | 1\' 5 6 6/ 5/ | 4. 3/ 4 1 | 0 4/ 3/ 4/ 5/ 6 | 3 4 3:2',
            backing=0 if mode=='solo' else 53))
    short_rest='1 0// 2:0.75 3 4 | 5 0// 4:0.75 3 2'
    cases.extend([
        dict(id='fast-rest',src=short_rest,bpm=155,breakSec=.004),
        dict(id='backed-rest',src=short_rest,bpm=144,mode='high',mix=.20,root=67),
        dict(id='backed-phrase',src='3/ 4/ 5 3 0/ 2/ | 1 2 3:2',bpm=112,mode='mix',mix=.15,root=67),
    ])
if __name__=='__main__':
    with lab() as p:
        p.evaluate(setup)
        rows=[]
        for case in cases:
            row=p.evaluate("opt=>caseAudio(opt)",case)
            rows.append(row)
            print(row['id'],row.get('bpm'),row.get('estimate'),row['expected'],row.get('detected'),
                  row['pitchEdits'],row['notationEdits'],row.get('text',row.get('error')),flush=True)
        label='transcription'+('-before' if 'baseline' in sys.argv else '')
        (OUT/(label+'.json')).write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding='utf8')
        print('Totals', {k:sum(r[k]for r in rows) for k in ('expected','pitchEdits','notationEdits')})
        if 'baseline' not in sys.argv:
            for row in rows:
                assert not row.get('error'),row
                assert row['monotonic'] and row['ranges'],row
                assert row['pitchEdits']==row['notationEdits']==row['autoEdits']==0,row
                assert abs(row['estimate']-row['bpm'])<=1,row
