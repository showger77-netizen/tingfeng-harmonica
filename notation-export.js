/* Editable, concert-pitch MusicXML. The two lyric lines are ordinary text,
   so the hole number and the slide arrow also work in other score editors. */
(() => {
  'use strict';
  const W=window.Wind;
  const xml=v=>W.esc(String(v??'').replace(/[\0-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]/gu,''));
  // A multiple of 960, below the MusicXML compatibility limit of 16383.
  // Factors 3, 5 and 7 allow common tuplets without rounded individual notes.
  const divisions=13440,unit=divisions/128;
  const types=['maxima','long','breve','whole','half','quarter','eighth','16th',
               '32nd','64th','128th','256th','512th','1024th'];
  const glyphs=[];
  for(const [i,type] of types.entries())for(let dots=0;dots<=3;dots++){
    const value=divisions*2**(5-i)*(2-2**(-dots));
    glyphs.push({value,type,dots});
  }
  glyphs.sort((a,b)=>b.value-a.value);
  const ratio=t=>[1,3,5,7].find(k=>t*k%unit===0);
  const power=t=>divisions*2**Math.floor(Math.log2(t/divisions));

  function barNotation(events){
    const output=[];
    // Round boundaries, never each length independently. Retain written bar
    // lines and a partial first or last measure exactly as played.
    let time=0,previous=0;
    const cells=events.map((s,i)=>{
      time+=s.len;
      const end=Math.round(time*divisions),ticks=end-previous;
      previous=end;
      return {s,ticks,hold:s.continued,tie:!!events[i+1]?.continued};
    });
    function write(cell,ticks,group){
      const {actual=1,normal=1}=group||{};
      // A non-standard value, e.g. from an unquantized MIDI performance, can
      // be represented with a duration alone. Do not invent a false note type.
      while(ticks>0){
        const glyph=ratio(ticks)&&glyphs.find(g=>g.value*normal<=ticks*actual&&g.value*normal%actual===0);
        const size=glyph?glyph.value*normal/actual:ticks;
        cell.ticks-=size;ticks-=size;
        output.push({s:cell.s,hold:cell.hold,tie:cell.tie||cell.ticks>0,size,glyph,group});
        cell.hold=true;
      }
    }
    for(let i=0;i<cells.length;){
      const c=cells[i],actual=ratio(c.ticks);
      if(!actual||actual===1){write(c,c.ticks);i++;continue;}
      // A triplet can contain a quarter and an eighth, or a dotted value.
      // Include intervening ordinary values until the next binary boundary.
      let end=i+1,total=c.ticks,lastTuplet=end;
      while(total%unit&&end<cells.length){
        const next=cells[end].ticks,k=ratio(next);
        if(k!==actual&&k!==1)break;
        total+=next;end++;
        if(k===actual)lastTuplet=end;
      }
      while(end>lastTuplet)total-=cells[--end].ticks;
      const normal=actual===3?2:4;
      while(total>0){
        // Tie across adjacent groups if a single long sound spans them.
        const span=total%unit?total:power(total);
        const base=glyphs.find(g=>!g.dots&&g.value*normal===span);
        const group={actual,normal,type:base?.type};
        const begin=output.length;
        let rest=span;
        while(rest>0){
          const part=cells[i],size=Math.min(rest,part.ticks);
          write(part,size,group);
          rest-=size;
          if(!part.ticks)i++;
        }
        if(output.length>begin+1){
          output[begin].start=true;
          output.at(-1).stop=true;
        }
        total-=span;
      }
    }
    return output;
  }

  function hole(n,hold){
    const f=n.f;
    const number=f?(f.d?String.fromCodePoint(9311+f.h):String(f.h)):'×';
    const color=!f?'#CA4E11':hold?'#658177':'#10584B';
    const line=(index,name,value,ink)=>'<lyric number="'+index+'" name="'+name+'" placement="below">'+
      '<syllabic>single</syllabic><text color="'+ink+'">'+value+'</text></lyric>';
    return line(1,'孔位',number,color)+(f?.p?line(2,'按键','↑','#CA4E11'):'');
  }
  function token(event,key,signature,accidentals){
    const {s,size,hold,tie,glyph,group,start,stop}=event,n=s.n;
    const rest=n.m===null;
    let shape='<rest/>',acc='',notation='',ties='';
    if(!rest){
      const v=W.score.spelling(n.m,key),octave=4+Math.floor(v.step/7);
      if(!Number.isInteger(n.m)||octave<0||n.m>127)
        throw Error('移调后有音超出可互换音域 C0 至 G9，请先调整八度。');
      const pos=(v.step%7+7)%7;
      shape='<pitch><step>'+'CDEFGAB'[pos]+'</step>'+(v.acc?'<alter>'+v.acc+'</alter>':'')+
        '<octave>'+octave+'</octave></pitch>';
      if(!hold&&v.acc!==(accidentals.get(v.step)??signature.alters[pos]??0)){
        acc='<accidental>'+['flat','natural','sharp'][v.acc+1]+'</accidental>';
        accidentals.set(v.step,v.acc);
      }
      for(const t of [hold&&'stop',tie&&'start'])if(t){
        ties+='<tie type="'+t+'"/>';notation+='<tied type="'+t+'"/>';
      }
    }
    // MusicXML dynamics are a percentage of MIDI velocity 90.
    const velocity=s.emphasis?.raw;
    const dynamics=!rest&&!hold&&velocity!=null?' dynamics="'+(+(velocity/.9).toFixed(4))+'"':'';
    const type=glyph?'<type>'+glyph.type+'</type>'+'<dot/>'.repeat(glyph.dots):'';
    const timing=group?'<time-modification><actual-notes>'+group.actual+'</actual-notes>'+
      '<normal-notes>'+group.normal+'</normal-notes>'+(group.type?'<normal-type>'+group.type+'</normal-type>':'')+
      '</time-modification>':'';
    if(start)notation+='<tuplet type="start" bracket="yes"/>';
    if(stop)notation+='<tuplet type="stop"/>';
    return '<note'+dynamics+'>'+shape+'<duration>'+size+'</duration>'+ties+'<voice>1</voice>'+type+acc+timing+
      (notation?'<notations>'+notation+'</notations>':'')+(rest?'':hole(n,hold))+'</note>';
  }
  function musicXML(song,notes,options={}){
    const opt={root:song.root,meter:song.meter,bpm:song.bpm,pickup:song.pickup,repeat:song.repeat,...options,song};
    if(!Number.isInteger(opt.root))throw Error('请先设置简谱中 1 的音高。');
    const {sequence,clock}=W.sound.timeline(notes,opt);
    if(!sequence.length)throw Error('请先选择需要导出的曲谱。');
    const key=W.pc(opt.root),signature=W.score.tonality(key);
    const bpm=W.timing.speed(opt.bpm);
    const tempos=W.files.tempoEvents(clock?.points,bpm,divisions);
    // A timing map extracted from a recording can have multiple adjustments
    // per note. Keep these audible without printing a metronome on every beat.
    const dense=tempos.length>Math.max(12,sequence.length/3);
    let change=0;
    // A key signature determines the pitch class of numbered "1", but not
    // its octave. This optional hint never replaces any written note data.
    const hint=W.files.practiceHint(W.timing.base(song),bpm,clock.points,tempos,divisions);
    const base='<miscellaneous>'+(opt.root>=0&&opt.root<=127?'<miscellaneous-field name="wind12-root-midi">'+
      opt.root+'</miscellaneous-field>':'')+(hint?'<miscellaneous-field name="wind12-practice">'+hint+
      '</miscellaneous-field>':'')+'</miscellaneous>';
    const lines=['<?xml version="1.0" encoding="UTF-8"?>','<score-partwise version="4.0">',
      '<work><work-title>'+xml(song.name)+'</work-title></work>',
      '<identification>'+(song.author?'<creator type="composer">'+xml(song.author)+'</creator>':'')+
      '<encoding><software>听风口琴</software></encoding>'+
      (song.source&&!song.user?'<source>'+xml(song.source)+'</source>':'')+base+'</identification>',
      '<part-list><score-part id="P1"><part-name>C 调半音阶口琴</part-name>'+
      '<score-instrument id="P1-I1"><instrument-name>Chromatic Harmonica</instrument-name></score-instrument>'+
      '<midi-instrument id="P1-I1"><midi-channel>1</midi-channel><midi-program>23</midi-program></midi-instrument>'+
      '</score-part></part-list>','<part id="P1">'];
    // Use the same performance order as playback. This also handles two
    // endings in editors which only read the written order of a part.
    let number=1,lastSignature;
    for(let first=0;first<sequence.length;){
      let end=first+1;
      while(end<sequence.length&&!sequence[end-1].n.bar&&sequence[end].i===sequence[end-1].i+1)end++;
      const bar=sequence.slice(first,end),meter=bar[0].n.meter||opt.meter;
      const pickup=!first&&bar.reduce((t,s)=>t+s.len,0)<W.meterLength(meter)-.001;
      const [beats,unit]=meter.split('/').map(Number);
      const time='<time><beats>'+beats+'</beats><beat-type>'+unit+'</beat-type></time>';
      lines.push(pickup?'<measure number="0" implicit="yes">':'<measure number="'+number+++'">');
      if(!first){
        lines.push('<attributes><divisions>'+divisions+'</divisions><key><fifths>'+signature.fifths+'</fifths></key>'+
          time+'<clef><sign>G</sign><line>2</line></clef></attributes>');
      }else if(meter!==lastSignature)lines.push('<attributes>'+time+'</attributes>');
      lastSignature=meter;
      const accidentals=new Map();
      const events=barNotation(bar);
      // A tie starting in the previous measure is represented by continued.
      if(sequence[end]?.continued)events.at(-1).tie=true;
      let tick=Math.round(bar[0].beat*divisions);
      for(const item of events){
        // Positive offsets place a direction *within* the current note or
        // rest. Mark the offset for playback as well as engraving.
        while(change<tempos.length&&tempos[change].tick<tick+item.size){
          const mark=tempos[change++],offset=Math.max(0,mark.tick-tick);
          const rate=+mark.bpm.toFixed(7);
          const hidden=dense&&change>1?' print-object="no"':'';
          lines.push('<direction placement="above"><direction-type><metronome'+hidden+'>'+
            '<beat-unit>quarter</beat-unit><per-minute>'+rate+'</per-minute></metronome></direction-type>'+
            (offset?'<offset sound="yes">'+offset+'</offset>':'')+'<sound tempo="'+rate+'"/></direction>');
        }
        lines.push(token(item,key,signature,accidentals));
        tick+=item.size;
      }
      if(end===sequence.length)lines.push('<barline location="right"><bar-style>light-heavy</bar-style></barline>');
      lines.push('</measure>');
      first=end;
    }
    lines.push('</part>','</score-partwise>');
    return lines.join('\n');
  }
  W.notationExport={musicXML};
})();
