/* File import, public ABC lookup and portable exports. File contents are parsed, never executed. */
(() => {
  'use strict';
  const W=window.Wind;
  const get=(el,s)=>el?.querySelector(s)?.textContent?.trim();
  const safeMeter=m=>/^(?:[1-9]|1[02])\/[248]$/.test(m)?m:'4/4';
  const bpmOf=x=>Math.round(W.limit(x,92,30,240));
  const cleanName=s=>{
    const name=String(s||'口琴练习').replace(/[<>:"/\\|?*\x00-\x1F]/g,'_').replace(/[. ]+$/,'');
    const chars=Array.from(name);
    return chars.length<=100?name:chars.slice(0,76).join('')+'…'+chars.slice(-23).join('');
  };
  const decoder=new TextDecoder();
  const toText=bytes=>decoder.decode(bytes);
  function download(name,data,type) {
    const url=URL.createObjectURL(new Blob([data],{type}));
    const link=document.createElement('a');
    link.href=url;link.download=cleanName(name);
    document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),60000);
  }
  function xmlDocument(s) {
    if(/<!ENTITY/i.test(s))throw Error('不支持包含实体定义的 XML 文件。');
    const d=new DOMParser().parseFromString(s,'application/xml');
    if(d.querySelector('parsererror'))throw Error('无法解析 XML，请检查文件格式。');
    return d;
  }
  async function unpackMXL(buffer) {
    const bytes=new Uint8Array(buffer),dv=new DataView(buffer);
    const u16=i=>dv.getUint16(i,true),u32=i=>dv.getUint32(i,true);
    let end=bytes.length-22;
    while(end>=0 && u32(end)!==0x06054b50)end--;
    if(end<0) throw Error('无法读取压缩的 MusicXML。');
    const count=u16(end+10),entries=new Map();
    let at=u32(end+16);
    if(count>1000)throw Error('MXL 文件内容过多。');
    for(let j=0;j<count;j++){
      if(u32(at)!==0x02014b50)throw Error('MXL 文件目录不完整。');
      let len=u16(at+28),name=toText(bytes.slice(at+46,at+46+len));
      entries.set(name,{mode:u16(at+10),size:u32(at+20),pos:u32(at+42)});
      at+=46+len+u16(at+30)+u16(at+32);
    }
    async function read(name) {
      const el=entries.get(name);
      if(!el) throw Error('未在压缩包中找到主谱。');
      let k=el.pos+30+u16(el.pos+26)+u16(el.pos+28);
      const data=bytes.subarray(k,k+el.size);
      if(el.mode===0)return toText(data);
      if(el.mode!==8 || !window.DecompressionStream)throw Error('当前浏览器不支持这个压缩格式。请导出未压缩的 MusicXML。');
      const r=new Blob([data]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader();
      let total=0,parts=[];
      while(true) {
        const {done,value}=await r.read();
        if(done)break;
        total+=value.length;
        if(total>16*1024*1024){await r.cancel();throw Error('解压后文件超过 16 MB。');}
        parts.push(value);
      }
      return await new Blob(parts).text();
    }
    let name;
    if(entries.has('META-INF/container.xml')){
      const meta=xmlDocument(await read('META-INF/container.xml'));
      name=meta.querySelector('rootfile')?.getAttribute('full-path');
    }
    return read(name||Array.from(entries.keys()).find(n=>!n.includes('/') && /\.(musicxml|xml)$/i.test(n)));
  }
  const dynamics={pppp:27,ppp:35,pp:44,p:54,mp:66,mf:80,f:96,ff:110,fff:121,ffff:126};
  const velocity=x=>W.clamp(Math.round(x),1,127);
  function attackVelocity(base,marks){
    const accent=marks.some(s=>['strong-accent','marcato','sf','sfz','sffz','fz'].includes(s))?31:
      marks.some(s=>['accent','>','emphasis'].includes(s))?21:0;
    return accent?velocity((base??76)+accent):base;
  }
  function trackResult(name,bpm,meter,events,source,root=60) {
    events=events.filter(n=>n.len>=1/64);
    if(!events.some(n=>n.m!=null))return null;
    let text='',held=false,signature=meter;
    const attacks=[];
    for(let i=0;i<events.length;i++){
      const n=events[i];
      if(n.m!==null&&(!Number.isInteger(n.m)||n.m<0||n.m>127))throw Error('请使用十二平均律的标准音高。');
      const tied=n.tie && n.m!=null && events[i+1]?.m===n.m;
      if(!held&&n.m!=null)attacks.push(n.velocity);
      held=tied;
      if(n.signature&&n.signature!==signature){
        signature=n.signature;
        text+='['+signature+'] ';
      }
      text+=W.degree(n.m,root)+W.formatLen(n.len)+(tied?'~':'')+(n.bar?' | ':' ');
    }
    const velocities=attacks.some(v=>v!=null)?attacks.map(v=>v??76):undefined;
    return {name,bpm:bpmOf(bpm),meter:safeMeter(meter),text:text.trim(),root,source,velocities};
  }
  // MIDI and MusicXML always carry the actual playback tempo. This optional
  // hint remembers what the practice presets meant. Discard it if another
  // editor has changed the standard tempo events or the written duration.
  const tempoTag='\x7dWind12/rate1 ';
  function clockKey(events,division){
    let sum=17,last=-1;
    for(const e of events){
      const micros=Math.round(6e7/e.bpm);
      if(micros===last)continue;
      const beat=e.at??e.tick/division;
      sum=(Math.imul(sum,31)+Math.round(beat*1e6))>>>0;
      sum=(Math.imul(sum,31)+micros)>>>0;last=micros;
    }
    return sum;
  }
  function practiceHint(base,bpm,points,events,division){
    if(!Number.isFinite(base)||!points?.length||base===bpm&&Number.isInteger(bpm))return '';
    return JSON.stringify([base,bpm,...points.at(-1),clockKey(events,division)]);
  }
  function recoverPractice(text,tracks,events,kind){
    if(!text||text.length>180||tracks.length!==1)return;
    let list;
    try{list=JSON.parse(text);}catch{return;}
    if(!Array.isArray(list)||list.length!==5||!list.every(Number.isFinite))return;
    const [base,bpm,length,total,key]=list;
    if(base<15||base>240||bpm<15||bpm>240||key!==clockKey(events))return;
    const t=tracks[0],ns=W.parse(t.text,t.root,t.meter),end=W.timing.count(ns);
    const points=t.timing?.[2]||[[0,0],[end,end*60/t.bpm]];
    if(Math.abs(length-end)>.001||Math.abs(total-points.at(-1)[1])>.003)return;
    const timing=W.timing.validate([base,kind,points.map(([x,y])=>[x,y*bpm/base])],ns);
    if(timing){t.timing=timing;t.bpm=bpm;}
  }
  // Tempo belongs to the whole score, including parts which only have rests
  // while the conductor changes pace. Integrate in written quarter-note beats,
  // independent of note boundaries and of the chosen voice or MIDI channel.
  function applyTempos(tracks,changes,kind,fallback){
    const marks=[{at:0,bpm:fallback}];
    changes.sort((a,b)=>a.at-b.at||a.priority-b.priority);
    for(const c of changes){
      if(c.bpm<5||c.bpm>2400)continue;
      const last=marks.at(-1);
      if(c.at<=last.at+1e-8)last.bpm=c.bpm;
      else marks.push({at:c.at,bpm:c.bpm});
    }
    const steps=marks.filter((c,i)=>!i||Math.abs(c.bpm-marks[i-1].bpm)>1e-8);
    const simple=bpm=>kind==='midi'?Math.round(60000000/bpmOf(bpm))===Math.round(60000000/bpm):
      Math.abs(bpm-bpmOf(bpm))<1e-8;
    const cache=new Map();
    for(const track of tracks){
      track.bpm=bpmOf(steps[0].bpm);
      if(steps.length===1&&simple(steps[0].bpm))continue;
      const notes=W.parse(track.text,track.root,track.meter),last=notes.at(-1),end=last.beat+last.len;
      if(!cache.has(end)){
        let points=[[0,0]];
        let seconds=0;
        for(let i=0;i<steps.length;i++){
          const {at,bpm}=steps[i];
          if(at>=end-1e-8)break;
          const next=Math.min(end,steps[i+1]?.at??end);
          const to=next>=end-1e-8?end:next;
          seconds+=(to-at)*60/bpm;
          points.push([to,seconds]);
        }
        // Some sequencers write tempo ramps at nearly every tick. Retain
        // exact cumulative time at the sampled knots and at the very end.
        if(points.length>10002){
          const stride=Math.ceil((points.length-1)/10001);
          points=points.filter((_,i)=>i%stride===0||i===points.length-1);
        }
        const base=bpmOf(60*end/seconds);
        cache.set(end,points.length===2&&simple(steps[0].bpm)?null:[base,kind,points]);
      }
      const timing=cache.get(end);
      if(timing){track.timing=timing;track.bpm=timing[0];}
    }
  }
  // MusicXML sound is already in quarters/minute. A visible metronome
  // marking may instead describe a dotted quarter, an eighth, etc.
  function xmlTempo(item,now,div,changes){
    const sound=item.localName==='sound'?item:item.querySelector('sound[tempo]');
    const explicit=Number(sound?.getAttribute('tempo'));
    let bpm=explicit;
    if(!(bpm>0)){
      const mark=item.querySelector('metronome');
      if(!mark)return;
      const units={whole:4,half:2,quarter:1,eighth:.5,'16th':.25,'32nd':.125,'64th':.0625};
      const beat=units[get(mark,'beat-unit')]||1;
      const dots=mark.querySelectorAll('beat-unit-dot').length;
      bpm=Number(get(mark,'per-minute'))*beat*(2-2**(-dots));
    }
    const offset=sound?.querySelector(':scope > offset')||item.querySelector(':scope > offset');
    const at=now+(offset&&offset.getAttribute('sound')!=='no'?Number(offset.textContent)/div:0);
    if(Number.isFinite(at)&&Number.isFinite(bpm)&&bpm>0)changes.push({at,bpm,priority:explicit>0?1:0});
  }
  function xmlVelocities(events,id,changes){
    const [staff,voice]=id.split(' · ');
    const points=changes.filter(p=>(!p.staff||p.staff===staff)&&(!p.voice||p.voice===voice));
    let level,accent=false,i=0;
    for(const n of events){
      if(n.m==null)continue;
      while(i<points.length&&points[i].at<=n.at+.000001){
        const change=points[i++];
        if(change.level!=null)level=change.level;
        if(change.accent)accent=true;
      }
      const mark=n.marks.find(s=>Object.hasOwn(dynamics,s));
      if(mark)level=dynamics[mark];
      if(accent){n.marks.push('sfz');accent=false;}
      n.velocity=n.explicit??attackVelocity(level,n.marks);
    }
  }
  function readXML(s) {
    const d=xmlDocument(s);
    const meter=safeMeter(get(d,'time beats')+'/'+get(d,'time beat-type'));
    const tempos=[];
    const savedRoot=Number(get(d,'identification > miscellaneous > miscellaneous-field[name="wind12-root-midi"]'));
    let tracks=[],titles=new Map();
    for(const el of d.querySelectorAll('score-part'))titles.set(el.id,get(el,'part-name'));
    for(let part of d.querySelectorAll('score-partwise > part')){
      let div=1,transpose=0,beat=0,signature=meter;
      const fifths=Number(get(part,'attributes key fifths')??get(d,'attributes key fifths'));
      const change=Number(get(part,'attributes transpose chromatic')||0);
      const pc=Number.isInteger(fifths)&&Math.abs(fifths)<=7&&Number.isInteger(change)?W.pc(fifths*7+change):0;
      const root=Number.isInteger(savedRoot)&&savedRoot>=36&&savedRoot<=107&&W.pc(savedRoot)===pc?savedRoot:60+pc;
      const voices=new Map(),changes=[],bars=[];
      for(const measure of part.querySelectorAll(':scope > measure')) {
        let now=0,last=0,span=0,group=new Map();
        for(const item of measure.children) {
          let type=item.localName;
          if(type==='attributes'){
            div=+(get(item,'divisions')||div);
            const sig=get(item,'time beats')+'/'+get(item,'time beat-type');
            if(safeMeter(sig)===sig)signature=sig;
            if(item.querySelector('transpose'))transpose=+(get(item,'chromatic')||0)+12*+(get(item,'octave-change')||0);
            continue;
          }
          if(type==='direction'||type==='sound'){
            xmlTempo(item,beat+now,div,tempos);
            const sound=type==='sound'?item:item.querySelector('sound[dynamics]');
            const number=sound?.getAttribute('dynamics');
            const mark=item.querySelector('dynamics > *')?.localName;
            const level=number!=null&&Number.isFinite(+number)&&+number>=0?velocity(+number*.9):
              Object.hasOwn(dynamics,mark)?dynamics[mark]:undefined;
            const accent=level==null&&['sf','sfz','sffz','fz'].includes(mark);
            const offset=+(get(sound,'offset')||get(item,'offset')||0)/div;
            if((level!=null||accent)&&Number.isFinite(offset))changes.push({at:beat+now+offset,
              level,accent,staff:get(item,'staff'),voice:get(item,'voice')});
            continue;
          }
          const len=+(get(item,'duration')||0)/div;
          if(!Number.isFinite(len)||len>1024)throw Error('谱面时值不支持。');
          if(type==='backup'){now=Math.max(0,now-len);continue;}
          if(type==='forward'){now+=len;span=Math.max(span,now);continue;}
          if(type!=='note'||item.querySelector('grace')||!len)continue;
          const chord=!!item.querySelector('chord'), voice=(get(item,'staff')||'1')+' · '+(get(item,'voice')||'1');
          if(!chord)last=now;
          const pitch=item.querySelector('pitch');
          if(!group.has(voice))group.set(voice,[]);
          const a=group.get(voice);
          if(pitch) {
            const m=(Number(get(pitch,'octave'))+1)*12+W.natural['CDEFGAB'.indexOf(get(pitch,'step'))]+Number(get(pitch,'alter')||0)+transpose;
            const marks=Array.from(item.querySelectorAll('articulations > *, notations dynamics > *'),el=>el.localName);
            const value=item.getAttribute('dynamics');
            const explicit=value!=null&&Number.isFinite(+value)?velocity(+value*.9):undefined;
            const n={m,len,t:last,at:beat+last,marks,explicit,tie:!!item.querySelector('tie[type="start"], tied[type="start"]')};
            if(chord&&a.at(-1)?.t===last){
              const other=a.at(-1);
              const top=other.m<m?n:other;
              top.marks.push(...(top===n?other:n).marks);
              a[a.length-1]=top;
            }
            else a.push(n);
          }
          if(!chord)now+=len;
          span=Math.max(span,now,last+len);
        }
        for(const id of new Set([...group.keys(),...voices.keys()])) {
          // A voice can enter after an introductory bar or after a long rest.
          if(!voices.has(id))voices.set(id,bars.map(b=>({m:null,...b,bar:true})));
          const dest=voices.get(id);
          const first=dest.length;
          let pos=0;
          for(const n of (group.get(id)||[])){
            if(n.t>pos+.0156)dest.push({m:null,len:n.t-pos});
            dest.push(n);pos=n.t+n.len;
          }
          if(span>pos+.0156)dest.push({m:null,len:span-pos});
          if(dest.length>first){
            dest[first].signature=signature;
            dest.at(-1).bar=true;
          }
        }
        if(span>0)bars.push({len:span,signature});
        beat+=span;
      }
      // <backup> and <forward> can interleave unrelated voices in the file.
      // Apply expression in score time, respecting optional voice/staff scopes.
      changes.sort((a,b)=>a.at-b.at);
      for(const [id,events] of voices) {
        xmlVelocities(events,id,changes);
        const t=trackResult((titles.get(part.id)||part.id||'乐器')+' · '+id,92,meter,events,'MusicXML 取所选声部的和弦最高音，按谱面顺序读取。',root);
        if(t)tracks.push(t);
      }
    }
    if(!tracks.length)throw Error('没有找到旋律。请导出分谱格式的 MusicXML（score-partwise）。');
    applyTempos(tracks,tempos,'xml',92);
    recoverPractice(get(d,'identification > miscellaneous > miscellaneous-field[name="wind12-practice"]'),tracks,tempos,'xml');
    return {title:get(d,'work-title')||get(d,'movement-title'),author:get(d,'creator[type="composer"]'),tracks};
  }
  // A standard MIDI note-on/off pair has no way to describe the position of a
  // barline, a pickup or an internal tie. Keep only those written boundaries in
  // one optional sequencer-specific event (non-commercial manufacturer 0x7D).
  // The MIDI itself is always authoritative for pitch, velocity and clock time.
  const layoutTag='\x7dWind12/1 ',layoutLimit=128000;
  function writtenMIDI(part,meter,ppq,signatures){
    const prefix=layoutTag+meter+' ';
    if(!part.layout?.startsWith(prefix))return;
    const items=part.layout.slice(prefix.length).split(' ');
    if(!items.length||items.length>5000)return;
    const written=[];
    let beat=0,attack=0,held=false,k=0;
    const tick=t=>Math.round(t*ppq);
    for(const item of items){
      const token=/^([NnRrTt])(\d+(?:\.\d+)?)$/.exec(item);
      if(!token)return;
      const flag=token[1],len=Number(token[2]);
      if(!(len>=1/64&&len<=64))return;
      const rest=flag.toLowerCase()==='r',tie=flag.toLowerCase()==='t';
      const n=part.ns[attack];
      if(rest){
        if(held)return;
      }else{
        if(!n||!held&&tick(n.t)!==tick(beat))return;
        if(!tie){
          if(tick(n.end)!==tick(beat+len))return;
          attack++;
        }
      }
      const cell={degree:W.degree(rest?null:n.m,60),len,bar:flag===flag.toUpperCase(),tie};
      if(k<signatures.length&&signatures[k].tick<=tick(beat)){
        if(!written.at(-1)?.bar||signatures[k].tick!==tick(beat))return;
        cell.meterChange=signatures[k++].meter;
      }
      written.push(cell);
      beat+=len;held=tie;
    }
    if(held||attack!==part.ns.length||tick(beat)!==tick(part.end)||signatures[k]?.tick<tick(beat))return;
    return W.serialize(written);
  }
  function readMIDI(buf,extract) {
    let i=0;
    const a=new Uint8Array(buf);
    let bound=a.length;
    function byte(){if(i>=bound)throw Error('MIDI 数据不完整。');return a[i++];}
    const big=n=>{let v=0;while(n--)v=v*256+byte();return v;};
    function variable(){
      let n=0;
      for(let j=0;j<4;j++){let b=byte();n=n*128+(b&127);if(b<128)return n;}
      throw Error('MIDI 时间数据错误。');
    }
    const str=n=>{let s=toText(a.subarray(i,i+n));i+=n;return s;};
    if(str(4)!=='MThd'||big(4)!==6||big(2)>1)throw Error('只支持标准 MIDI 0 和 1 型。');
    const count=big(2), ppq=big(2);
    if(!ppq||ppq>32767||count>512)throw Error('MIDI 时间格式不支持。');
    let parts=[],hint;
    const marks=new Map();
    const tempos=[];
    for(let j=0;j<count;j++){
      if(str(4)!=='MTrk')throw Error('MIDI 音轨数据错误。');
      const size=big(4), end=i+size;
      if(end>a.length)throw Error('音轨数据不完整。');
      bound=end;
      let name='音轨 '+(j+1),running=0,t=0,layout;
      const open=new Map(),channels=new Map();
      while(i<end) {
        t+=variable();
        let status=byte();
        if(status<128){if(!running)throw Error('MIDI 消息错误。');status=running;i--;}
        if(status===255) {
          const code=byte(),len=variable(),next=i+len;
          if(next>end)throw Error('MIDI 音轨事件长度有误。');
          if(code===47)break;
          if(code===81&&len===3){
            const micros=big(3);
            if(micros)tempos.push({at:t/ppq,bpm:60000000/micros,priority:j===0?1:0});
          }
          if(code===88&&len>=2){
            const signature=byte()+'/'+2**byte();
            if(safeMeter(signature)===signature&&(!marks.has(t)||j===0))marks.set(t,signature);
          }
          if(code===3&&len<256)name=str(len);
          if(code===127&&!t&&!layout&&len>layoutTag.length&&len<=layoutLimit&&a[i]===125){
            const data=toText(a.subarray(i,next));
            if(data.startsWith(layoutTag))layout=data;
            else if(data.startsWith(tempoTag)&&count===1)hint=data.slice(tempoTag.length);
          }
          i=next;continue;
        }
        if(status>=240){
          const skip=variable();
          if(i+skip>end)throw Error('MIDI 音轨事件长度有误。');
          i+=skip;continue;
        }
        running=status;
        let op=status>>4,ch=status&15,key=byte(),v=(op===12||op===13)?0:byte();
        if(ch===9 || !(op===8||op===9))continue;
        const id=ch*128+key,start=open.get(id),on=op===9&&v>0;
        // Some sequencers write the new attack before the preceding release
        // at the same tick. Do not erase that second attack and its velocity.
        if(!on&&start?.retrigger&&start.t===t){start.retrigger=false;continue;}
        if(start){
          open.delete(id);
          if(!channels.has(ch))channels.set(ch,[]);
          if(t>start.t)channels.get(ch).push({t:start.t/ppq,end:t/ppq,m:key,velocity:start.v});
        }
        if(on)open.set(id,{t,v,retrigger:!!start&&t>start.t});
      }
      i=end;bound=a.length;
      for(let [ch,ns] of channels)if(ns.length)parts.push({name:name+' · 通道 '+(ch+1),ns,end:t/ppq,layout:channels.size===1?layout:null});
    }
    const meter=marks.get(0)||'4/4',signatures=[];
    for(const [tick,value] of [...marks].sort((a,b)=>a[0]-b[0])){
      if(value!==(signatures.at(-1)?.meter||meter))signatures.push({tick,at:tick/ppq,meter:value});
    }
    // Catalogued vocal tracks need their absolute time before generic file import splits voices.
    if(typeof extract==='function')return extract({parts,meter,tempos,ppq,signatures});
    let tracks=[];
    for(let part of parts) {
      const list=part.ns.sort((a,b)=>a.t-b.t || b.m-a.m),mel=[];
      const original=writtenMIDI(part,meter,ppq,signatures);
      if(original){
        tracks.push({name:part.name+'（'+list.length+' 音）',text:original,velocities:list.map(n=>n.velocity),
          root:60,meter,source:'已保留 MIDI 的谱面分节、弱起、连音、休止与逐音力度。'});
        continue;
      }
      for(let n of list){
        const last=mel.at(-1);
        if(last&&n.t<last.end&&n.t-last.t<.055){if(n.m>last.m)mel[mel.length-1]=n;}
        else mel.push(n);
      }
      const events=[];
      // Preserve notated short rests and tuplets. Round absolute positions,
      // not individual durations, so rounding never builds up over the piece.
      const snap=t=>Math.abs(t*192-Math.round(t*192))<1e-7?t:Math.round(t*48)/48;
      let t=0;
      for(let j=0;j<mel.length;j++){
        let start=snap(mel[j].t),end=snap(mel[j].end),next=snap(mel[j+1]?.t??mel[j].end);
        end=next-end<1/64?next:end;
        if(start>t)events.push({m:null,len:start-t});
        if(end>start)events.push({m:mel[j].m,len:end-start,velocity:mel[j].velocity});
        t=Math.max(end,start);
      }
      if(snap(part.end)-t>=1/64)events.push({m:null,len:snap(part.end)-t});
      try{
        if(!events.length)continue;
        const text=W.fromEvents(events,60,meter,0,signatures.map(x=>({...x,at:snap(x.at)})));
        const velocities=events.filter(n=>n.m!==null).map(n=>n.velocity);
        tracks.push({velocities,name:part.name+'（'+mel.length+' 音）',text,root:60,meter,source:'MIDI 已分轨，跳过鼓组，同一时刻取最高音。读取速度、拍号变化和音符力度。'});
      }catch(err){if(parts.length===1)throw err;}
    }
    if(!tracks.length)throw Error('未找到可用的旋律音轨。');
    applyTempos(tracks,tempos,'midi',120);
    recoverPractice(hint,tracks,tempos,'midi');
    return {tracks};
  }
  const alteration={sharp:1,flat:-1,dblsharp:2,dblflat:-2,natural:0};
  function readABC(abc) {
    if(!window.ABCJS)throw Error('无法加载 ABC 解析器，请检查 assets 文件夹。');
    if(abc.length>200000)throw Error('ABC 文件过长，请拆分乐曲。');
    const tune=ABCJS.parseOnly(abc,{})[0];
    if(!tune?.lines)throw Error('没有识别到 ABC 乐谱。');
    let key={},temp={},list=[],ratio=1,loudness;
    for(const line of tune.lines) {
      const staff=line.staff?.[0];
      if(!staff)continue;
      if(staff.key) {
        key={};
        for(let a of staff.key.accidentals||[])key[a.note.toUpperCase()]=alteration[a.acc]||0;
      }
      for(let b of staff.voices?.[0]||[]) {
        if(b.el_type==='bar'){
          if(list.length)list.at(-1).bar=true;
          temp={};continue;
        }
        if(b.el_type!=='note')continue;
        if(b.startTriplet)ratio=b.tripletMultiplier||2/b.startTriplet;
        let len=4*b.duration*ratio;
        if(b.endTriplet)ratio=1;
        if(!len||len<.0156)continue;
        let m=null,tie=false,step;
        for(let p of b.pitches||[]) {
          const index=(p.pitch%7+7)%7;
          if(p.accidental)temp[p.pitch]=alteration[p.accidental]||0;
          const prior=list.at(-1),carry=p.endTie&&prior?.tie&&prior.step===p.pitch&&!p.accidental;
          const v=carry?prior.m:60+12*Math.floor(p.pitch/7)+W.natural[index]+(temp[p.pitch]??key['CDEFGAB'[index]]??0);
          if(m===null||v>m){m=v;tie=!!p.startTie;step=p.pitch;}
        }
        const marks=b.decoration||[];
        const level=marks.find(s=>Object.hasOwn(dynamics,s));
        if(level)loudness=dynamics[level];
        if(b.rest?.type==='multimeasure'){
          const count=Number(b.rest.text);
          if(!Number.isInteger(count)||count<1||count+list.length>5000)throw Error('多小节休止数量超出范围。');
          for(let i=0;i<count;i++)list.push({m:null,len:len/count,bar:true});
        }else list.push({m,len,bar:false,tie,step,velocity:attackVelocity(loudness,marks)});
      }
    }
    const mf=tune.getMeterFraction(),tempo=tune.metaText?.tempo;
    const unit=tempo?.duration?.reduce((sum,x)=>sum+x,0)||.25;
    const bpm=tempo?.bpm?tempo.bpm*4*unit:90;
    const track=trackResult('ABC 主旋律',bpm,mf.num+'/'+mf.den,list,'ABC 读取第一条旋律，和弦取最高音。未展开反复和装饰音。');
    if(!track)throw Error('没有可用音符。');
    return {title:tune.metaText.title,tracks:[track]};
  }
  // Historical melody lines only. See SOURCES.md for the precise printed
  // pages. Q values are practice tempos, not metronome marks in the prints.
  const publicScores=[
    {id:'smm-413',title:'Auld Lang Syne（友谊地久天长 · 1796 原刊谱）',
      composer:'Robert Burns 采风 / James Johnson 编',year:1796,type:'苏格兰歌曲',
      publication:'爱丁堡《The Scots Musical Museum》Vol. V No. 413，第 426 页',
      abc:`X:413
T:Auld Lang Syne
M:4/4
L:1/16
Q:1/4=84
K:D
A2 | d3d e2f2 A3B A2F2 | d3f e3d B4 (dB3) |
A3F E2D2 E3D E3F | A4 B3A A6 A2 |
d4 (e2f2) A3B A2F2 | (d3f) e2d2 B6 (dB) |
A2F2 E2D2 E3D E2F2 | A4 TB3A {A}d6 |]`},
    {id:'clari-home',title:'Home! Sweet Home!（甜蜜的家 · 1823 首刊谱）',
      composer:'Henry Rowley Bishop',year:1823,type:'歌剧选曲',
      publication:'伦敦《Clari, or the Maid of Milan》，Goulding, D’Almaine, Potter & Co.，第 27–29 页',
      abc:`X:1
T:Home! Sweet Home!
M:2/4
L:1/16
Q:1/4=68
K:E
E2 | (G3A) A3B | B3G G4 | (A3G) A2F2 | G4-G2 E E |
(G3A) A3B | B4 G2B2 | (A3G) A2F2 | E4-E2 B2 |
(e3d) {d}c3B | B4 G2B2 | (A3G) A2F2 | G4-G2 B2 |
(e3d) {d}c3B | B4 G2B2 | B2 A4 F2 | E8 |
B8 | (A4 F4) | E4 F4 | G4-G2 B2 |
(e3d) {d}c3B | (B4 G2) B2 | (Bc) A2 HF4 | E4-E2 z2 |
z8 | z8 | z6 E2 | (G3A) A2B2 | B4 G2B2 | (A3G) A2F2 | G4-G3 E |
(G3A) A2B2 | B3G (G2B2) | B A3 (F3E) | E4-E2 B2 |
(e3d) {d}c3B | B2 G4 B2 | {B}(A3G) A2F2 | G4-G2 B B |
(e3d) {d}c3B | B3G (G2B2) | B2 A2-A2 F2 | E8 |
B8 | (A4 F4) | E4 HF4 | HG6 B2 |
(e3d) {d}c3B | (B4 G2) B2 | (Bc) A2 HF4 | E4-E2 |]`},
    {id:'chappell-green',title:'Greensleeves（绿袖子 · 1859 古调刊本）',
      composer:'英格兰传统曲调 / William Chappell 编',year:1859,type:'英格兰古调',
      publication:'伦敦《Popular Music of the Olden Time》Vol. I，第 230 页，Oldest Copy',
      arrangement:'为适配最低音，旋律整体升高八度。',
      abc:`X:1
T:Greensleeves
M:6/8
L:1/16
Q:1/4=84
K:Em
e2 | g4 a2 (b3c') b2 | a4 f2 (d3e) f2 | g4 e2 (e3^d) e2 | f4 ^d2 B4 e2 |
g4 a2 (b3c') b2 | a4 f2 (d3e) f2 | g3f e2 ^d3^c d2 | e4 e2 e4 z2 |
d'6 d'3^c' b2 | a4 f2 (d3e f2) | (g4 e2) (e3^d) e2 | f4 ^d2 B6 |
d'6 d'3^c' b2 | a4 f2 (d3e) f2 | g3f e2 ^d3^c d2 | e6 e6 |]`}
  ];
  const sessionMeter={jig:'6/8',reel:'4/4',polka:'2/4',waltz:'3/4',hornpipe:'4/4','slip jig':'9/8','slide':'12/8',mazurka:'3/4','three-two':'3/2',barndance:'4/4',strathspey:'4/4'};
  async function session(path,signal) {
    let problem;
    for(let attempt=0;attempt<2;attempt++){
      const request=new AbortController();
      const stop=()=>request.abort();
      if(signal?.aborted)throw Error('查询已取消。');
      signal?.addEventListener('abort',stop,{once:true});
      const timer=setTimeout(stop,9500);
      try{
        const r=await fetch('https://thesession.org/tunes/'+path,{credentials:'omit',referrerPolicy:'no-referrer',signal:request.signal});
        if(r.ok)return await r.json();
        if(r.status<500)throw Error('在线曲库未提供该结果，请稍后重试。');
        problem=Error('在线曲库暂时无法访问，请稍后重试。');
      }catch(e){
        if(signal?.aborted||(!request.signal.aborted&&!(e instanceof TypeError)))throw e;
        problem=Error('在线曲库连接超时。本地曲库和转谱仍可用。');
      }finally{
        clearTimeout(timer);signal?.removeEventListener('abort',stop);
      }
      if(!attempt)await new Promise(r=>setTimeout(r,500));
    }
    throw problem;
  }
  async function findOnline(q,signal){
    const result=await session('search?format=json&q='+encodeURIComponent(q),signal);
    return (result.tunes||[]).filter(t=>Number.isSafeInteger(+t.id)).slice(0,20);
  }
  async function lookup(id,signal){
    if(!/^\d+$/.test(id))throw Error('曲谱编号无效。');
    const data=await session(id+'?format=json',signal);
    const tracks=[];
    for(let item of (data.settings||[]).slice(0,16)) {
      let key=item.key||'C';
      let meter=sessionMeter[data.type]||'4/4';
      const abc='X:1\nT:Melody\nM:'+meter+'\nL:1/8\nK:'+key+'\n'+item.abc.replace(/!\s/g,'\n');
      try{
        const t=readABC(abc).tracks[0];
        t.name=key+' · '+(item.member?.name||'版本 '+(tracks.length+1));
        t.source='The Session · '+t.name+' · https://thesession.org/tunes/'+id+'#setting'+(+item.id||0)+' 。按谱面顺序演奏，未展开反复。';
        W.parse(t.text,t.root,t.meter);tracks.push(t);
      }catch{}
    }
    if(!tracks.length)throw Error('这首曲子没有可转换的 ABC 旋律。');
    return {title:data.name,author:'The Session',tracks};
  }
  async function readFile(file) {
    if(file.size>16*1024*1024)throw Error('乐谱文件最大 16 MB。');
    const ext=file.name.split('.').pop().toLowerCase();
    if(ext==='mxl')return readXML(await unpackMXL(await file.arrayBuffer()));
    if(['mid','midi'].includes(ext))return readMIDI(await file.arrayBuffer());
    const text=await file.text();
    if(ext==='abc')return readABC(text);
    if(ext==='txt') {
      if(/^%--+/m.test(text))return W.drafts.read(text);
      return W.textScore.read(text);
    }
    return readXML(text);
  }
  // Convert playback's already scaled and unfolded clock to standard tempo
  // events. Only the event positions are rounded to the file's tick grid.
  function tempoEvents(points,bpm,division){
    const events=[];
    for(let i=1;i<(points?.length||0);i++){
      const [a,s]=points[i-1],[b,t]=points[i];
      const tick=Math.round(a*division),rate=60*(b-a)/(t-s);
      if(!Number.isSafeInteger(tick)||tick<0||!Number.isFinite(rate)||rate<=0||t<=s)continue;
      if(events.at(-1)?.tick===tick)events.pop();
      if(events.length&&Math.abs(events.at(-1).bpm-rate)<1e-7)continue;
      events.push({tick,bpm:rate});
    }
    if(events[0]?.tick!==0)events.unshift({tick:0,bpm});
    return events;
  }
  function midiFile(notes,bpm,meter,points,base) {
    const be=(x,k)=>Array.from({length:k},(_,j)=>(x>>(8*(k-j-1)))&255);
    const variable=n=>{let a=[n&127];while(n>>=7)a.unshift(128|n&127);return a;};
    const ppq=960;
    const tempos=tempoEvents(points,bpm,ppq),track=[];
    let change=0,written=0,prior;
    // Merge the tempo stream with the note stream on absolute ticks, so a
    // mid-note change never splits a note, retriggers a tie or loses a rest.
    function emit(at,...data){
      while(change<tempos.length&&tempos[change].tick<=at){
        const {tick,bpm}=tempos[change++];
        const micros=W.clamp(Math.round(60000000/bpm),1,0xffffff);
        if(micros===prior)continue;
        track.push(...variable(tick-written),255,81,3,...be(micros,3));
        written=tick;prior=micros;
      }
      track.push(...variable(at-written),...data);
      written=at;
    }
    let signature;
    const timeSignature=(tick,value)=>{
      if(value===signature)return;
      const [num,den]=value.split('/').map(Number);
      emit(tick,255,88,4,num,Math.log2(den),24,8);
      signature=value;
    };
    timeSignature(0,notes[0]?.meter||meter);
    emit(0,192,22);
    const hint=practiceHint(base,bpm,points,tempos,ppq);
    if(hint){
      const encoded=new TextEncoder().encode(tempoTag+hint);
      track.push(0,255,127,...variable(encoded.length),...encoded);
    }
    const rest=n=>n.m==null||n.m<0||n.m>127;
    const tied=(n,j)=>!!n.tie&&!rest(n)&&notes[j+1]?.m===n.m;
    const layout=notes.map((n,j)=>{
      const flag=rest(n)?'r':tied(n,j)?'t':'n';
      return (n.bar?flag.toUpperCase():flag)+n.len;
    });
    const payload=new TextEncoder().encode(layoutTag+(notes[0]?.meter||meter)+' '+layout.join(' '));
    if(payload.length<=layoutLimit){
      track.push(0,255,127,...variable(payload.length));
      for(const b of payload)track.push(b);
    }
    let held=false,beat=0,position=0;
    for(const [j,n]of notes.entries()) {
      const start=position;
      timeSignature(start,n.meter||meter);
      beat+=n.len;
      position=Math.max(start+1,Math.round(beat*ppq));
      if(rest(n))continue;
      if(!held)emit(start,144,n.m,velocity(n.velocity||88));
      held=tied(n,j);
      if(!held)emit(position,128,n.m,0);
    }
    emit(position,255,47,0);
    return new Uint8Array([77,84,104,100,0,0,0,6,0,0,0,1,...be(ppq,2),77,84,114,107,...be(track.length,4),...track]);
  }
  W.files={readFile,readXML,readABC,publicScores,readMIDI,midiFile,tempoEvents,practiceHint,findOnline,lookup,download,cleanName};
})();
