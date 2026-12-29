/* A written quarter note is a coordinate, not a duration. A source clock maps
   that coordinate to elapsed seconds in the reference recording or MIDI.
   The rounded BPM is only a label and a reference for manual practice speed. */
(() => {
  'use strict';
  const W=window.Wind,eps=1e-6;
  const descriptions={
    audio:['录音拍点校核','原录音拍点与配套 MIDI 交叉校核，保留曲中速度变化。'],
    refined:['录音拍点','按录音选段的拍点对齐。'],
    clip:['录音片段','按录音片段的起止时间换算，段内速度为近似值。'],
    user:['录音标记','根据标注者给出的录音时间换算。'],
    related:['同曲参考','按同一首歌的其他录音片段换算，本段没有独立拍点。'],
    estimate:['速度待核','没有可靠的原录音拍点，暂按参考速度播放。'],
    reference:['原曲参考','按原唱录音的速度资料及本谱时值换算，未逐拍对齐。'],
    section:['分段参考','按原录音的乐句时间分段换算，句内采用平均速度。'],
    midi:['MIDI 速度','按 MIDI 的速度事件播放。'],
    xml:['谱面速度','按 MusicXML 标记的速度播放。'],
    source:['原声时间','按转谱时识别到的原声起音位置播放。'],
    matched:['录音校速','按本机录音与谱面中吻合的旋律估算速度，保留谱中原有的快慢变化。'],
    exercise:['练习速度','这组练习没有对应的原曲录音。'],
    traditional:['参考速度','这份传统旋律或古典选段没有指定录音，采用练习谱的速度。'],
    score:['谱面速度','按导入或填写的速度播放。']
  };
  // See SOURCES.md for the recording editions and beat-unit conversions.
  // These values refer to *our score's* quarter notes, including reductions.
  const reference={
    sky:116,always:126,free:151,
    'jay-daoxiang':82,'jay-qinghuaci':108,'jay-lantingxu':76,'jay-dengnixiake':74,
    'jay-feng':67,'jay-anhao':63,'jay-fanfangxiangdezhong':95,'jay-juliwobupei':54,
    'jay-geiwoyishougedeshijian':118,'jay-yedediqizhang':85
  };
  const detail={
    sky:'参考久石让为宫崎骏 1986 年电影《天空之城》创作的片头配乐《从天而降的少女》（空から降ってきた少女）。电影原声约 2 分 28 秒，这份 43 小节口琴谱约 1 分 29 秒。116 BPM 为曲目参考值，未逐拍对齐录音。',
    always:'原图未标速度，参照木村弓原唱分段换算。3/4 拍，从弱起到下一段弱起的 51 拍约 24.1 秒。',
    free:'Daniel Powter 录音的主歌 16 小节约 25.4 秒。本谱按双倍拍数写，四分音符约 151 BPM，原图标 130。'
  };
  // Links come only from the local catalog. Imported metadata cannot supply a URL.
  const references=new Map([
    ['sky',['https://songbpm.com/%40joe-hisaishi/the-girl-who-fell-from-the-sky']],
    ['always',['https://www.lyricdown.com/lrc/always-with-me-1943490']],
    ['free',['https://www.beatport.com/track/free-loop/25654436']],
    ['jay-daoxiang',['https://www.guitarworld.com.cn/pu/q76532']],
    ...Object.entries({
      qinghuaci:'qing-hua-ci',lantingxu:'lan-ting-xu-CjYausTns3',dengnixiake:'deng-ni-xia-ke-mJJQWvWi1H',
      feng:'feng',anhao:'an-hao-vtAnH9fRlY',fanfangxiangdezhong:'fan-fang-xiang-de-zhong',
      juliwobupei:'wo-bu-pei-KfLHNCuElM',geiwoyishougedeshijian:'gei-wo-yi-shou-ge-de-shi-jian-DrZ3heBw2Z',
      yedediqizhang:'ye-de-di-qi-zhang'
    }).map(([key,path])=>['jay-'+key,['https://songbpm.com/%40jay-chou/'+path]]),
    ...Object.entries(W.tempoNotes||{})
  ]);
  const catalog=new Map();
  // Presets must multiply the reference clock exactly. Integer BPM rounding
  // can lose more than a second per verse when someone practices at half speed.
  function speed(value){return +W.limit(value,90,15,240).toFixed(6);}
  function count(notes){const last=notes.at(-1);return last?last.beat+last.len:0;}
  for(const song of W.library||[]){
    let data=W.popTiming?.[song.id]||W.worldTiming?.[song.id];
    if(reference[song.id]){
      const bpm=reference[song.id],end=count(W.parse(song.src,song.root,song.meter));
      data=[bpm,'reference',[[0,0],[end,end*60/bpm]]];
      if(song.id==='always'){
        // Phrase starts in the first verse at 5.46, 17.07, 29.56 and
        // 40.37 s. The next verse is at 53.87 s. The last written rest extends
        // beyond that point, so retain the last phrase's pace there.
        data=[126,'section',[[0,0],[24,11.61],[51,24.10],[75,34.91],[102,48.41],[106,50.41]]];
      }
    }
    // Keep a reference for constant-tempo folk songs and exercises as well.
    // A practice copy should still know what 1× meant before it was saved.
    if(!data){
      if(song.pop||song.id.startsWith('hook-'))continue;
      const end=count(W.parse(song.src,song.root,song.meter));
      data=[song.bpm,song.category==='练习'?'exercise':'traditional',[[0,0],[end,end*60/song.bpm]]];
    }
    catalog.set(song.id,data);
    song.bpm=data[0];
    song.source=(song.source||'').replace('，采用固定速度','').replace('按固定速度重新配奏','按选段重新配奏')
      .replace('固定练习速度，','').replace(/图中未标速度，[^。]+。/,'');
  }
  function record(song){
    const key=song?.reference||song?.id;
    return song?.timing||catalog.get(key)||(W.olderEditions&&Object.hasOwn(W.olderEditions,key)?W.olderEditions[key].timing:undefined);
  }
  function base(song){return record(song)?.[0]??song.bpm;}
  function resume(song,old){
    if(!old?.tempoSet||!Number.isFinite(old.bpm)||old.bpm<15)return song.bpm;
    // Never turn yesterday's manual speed-up into the new default.
    return Math.min(old.bpm,base(song));
  }
  function forExport(song,notes,bpm){
    const data=record(song);
    if(data||song.bpm===bpm||!song.bpm)return data;
    const end=count(notes);
    return [song.bpm,'score',[[0,0],[end,end*60/song.bpm]]];
  }
  function info(song){
    const data=record(song);
    const type=data?.[1]||(song?.user?'score':song?.category==='练习'?'exercise':
      song?.pop||song?.id?.startsWith('hook-')?'estimate':'traditional');
    const [name,description]=type==='score'&&(song?.reference||song?.id)?.startsWith('hook-')
      ?['原谱标速','按原谱标明的速度演奏。这一选段没有可靠的录音拍点。']
      :descriptions[type]||descriptions.estimate;
    const id=song?.reference||song?.id;
    const [url,explanation]=type==='matched'?[]:references.get(id)||[];
    // A previously exported score may carry an older or manually edited clock.
    if(id==='sky'&&data!==catalog.get(id)&&data?.[0]!==reference.sky)
      return {type,name,note:description,points:data?.[2],variable:data?.[2]?.length>2};
    const note=type==='matched'?description:detail[id]||explanation||description;
    return {type,name,note,url,points:data?.[2],variable:data?.[2]?.length>2};
  }
  function validate(data,notes){
    if(!Array.isArray(data)||data.length!==3)return;
    const [bpm,type,points]=data;
    if(!Number.isFinite(bpm)||bpm<15||bpm>240||!Object.hasOwn(descriptions,type)||
       !Array.isArray(points)||points.length<2||points.length>10002)return;
    let a=0,b=0;
    for(let i=0;i<points.length;i++){
      const p=points[i];
      if(!Array.isArray(p)||p.length!==2||!p.every(Number.isFinite))return;
      const [x,y]=p;
      if(i===0?x!==0||y!==0:x<=a+1e-8||y<=b+1e-8||(y-b)/(x-a)>12||(y-b)/(x-a)<.025)return;
      a=x;b=y;
    }
    if(Math.abs(a-count(notes))>.001||b>43200)return;
    return data;
  }
  function lookup(points,x,col=0){
    let low=0,high=points.length-1;
    while(high-low>1){
      const mid=(low+high)>>1;
      if(points[mid][col]<=x)low=mid;else high=mid;
    }
    const p=points[low],q=points[high],other=1-col;
    return p[other]+(x-p[col])*(q[other]-p[other])/(q[col]-p[col]);
  }
  function cut(points,start,end,scale=1){
    const origin=lookup(points,start),last=lookup(points,end);
    const out=[[0,0]];
    for(const [x,y] of points)if(x>start+eps&&x<end-eps)out.push([x-start,(y-origin)*scale]);
    out.push([end-start,(last-origin)*scale]);
    return out;
  }
  function fromPoints(points){
    const [end,total]=points.at(-1);
    const step=points.length===2?total/end:0;
    // A pickup or a swung half-beat is not a suitable click interval for the
    // whole count-in. Average the first two written quarters for negative time.
    const start=Math.min(2,end),lead=step||lookup(points,start)/start;
    const at=step?b=>b*step:b=>b<0?b*lead:lookup(points,b);
    const beat=step?t=>t/step:t=>t<0?t/lead:lookup(points,t,1);
    const span=(b,d)=>at(b+d)-at(b);
    return {points,end,total,at,beat,span,lead};
  }
  function make(sequence,end,opts={}){
    const bpm=opts.bpm||opts.song?.bpm||90;
    const data=opts.timing||record(opts.song);
    if(!data||!sequence.length||end<=0)return fromPoints([[0,0],[end||1,(end||1)*(60/bpm)]]);
    const [base,,points]=data,scale=base/bpm;
    const result=[[0,0]];
    // Only a discontinuity in written position (repeat or alternate ending)
    // starts a new piece. Never re-quantize an attack at a bar or a tie.
    for(let i=0,j=0;i<sequence.length;i=j){
      j=i+1;
      while(j<sequence.length&&sequence[j].i===sequence[j-1].i+1)j++;
      const b=sequence[i].beat,first=sequence[i].n.beat??b;
      const len=(sequence[j]?.beat??end)-b,offset=result.at(-1)[1];
      for(const [x,y]of cut(points,first,first+len,scale).slice(1))result.push([b+x,offset+y]);
    }
    return fromPoints(result);
  }
  W.timing={record,info,validate,lookup,cut,fromPoints,make,count,speed,base,resume,forExport};
})();
