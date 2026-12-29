/* Readable UTF-8 scores. The numbered melody is authoritative when edited.
   Hole numbers are a second line for the player, never another melody. */
(() => {
  'use strict';
  const W=window.Wind;
  const prefs={low:'优先 4 / 8 孔',high:'优先 5 / 9 孔',near:'就近换孔'};
  const plain=s=>String(s??'').replace(/[\r\n]/g,' ').trim();
  const heading=/^1\s*=\s*([A-G][♯♭#b]?)([2-7])?\s+((?:[1-9]|10|12)\/[248])\s+(?:♩|BPM)\s*=\s*(\d{2,3}(?:\.\d{1,6})?)\s*$/i;
  const barLabel=/^(?:弱起|第\s*\d+\s*小节)\s+(.+)$/;
  function symbol(n){
    const f=n.f;
    const hole=f?(f.d?String.fromCodePoint(9311+f.h):String(f.h))+(f.p?'↑':''):(n.m===null?'休':'×');
    return (n.hold?'~':'')+hole;
  }
  function write(song,ns,opt,withTabs=false){
    const data=W.picture.metadata(song,ns,opt);
    const {root,meter,instrument,repeat,reference,velocities}=data;
    const lines=['曲名　'+plain(data.name),'作者　'+plain(data.author),
      '1 = '+W.pitchName(root)+'　'+meter+'　♩ = '+data.bpm,
      '同音孔　'+prefs[instrument.pref],'12 孔按键吸　'+(instrument.highD?'D7':'C7')];
    if(reference)lines.push('曲库编号　'+reference);
    if(repeat)lines.push('反复　'+repeat[0]+'–'+repeat[1]+' 小节，第二遍跳过末小节');
    if(withTabs)lines.push('12 孔 C 调 · 数字吹，带圈吸，↑ 按键，~ 保持，休 表示休止');
    lines.push('');
    const notes=root===opt.root?ns:ns.map(n=>({...n,degree:W.degree(n.m,root)}));
    let melody=[],tabs=[];
    for(const n of notes){
      melody.push(W.asToken(n));
      if(withTabs)tabs.push(symbol(n));
      if(!n.bar)continue;
      const bar=n.measure-Number(!!opt.pickup);
      if(withTabs)lines.push((bar?'第 '+bar+' 小节':'弱起')+'　'+melody.join(' '),'孔位　'+tabs.join(' '),'');
      else lines.push(melody.join(' ')+' |');
      melody=[];tabs=[];
    }
    // The library already supplies its own attack velocities. Only include a
    // velocity table for a performance which cannot be recovered from it.
    if(velocities){
      const origin=reference&&W.scoreReference(reference);
      const existing=origin&&W.rhythm.velocities(origin,ns);
      if(!existing||velocities.some((v,i)=>v!==existing[i]))lines.push('','逐音力度　'+velocities.join(' '));
    }
    if(data.timing&&(!reference||JSON.stringify(data.timing)!==JSON.stringify(W.timing.record({id:reference}))))
      lines.push('','演奏时间　'+JSON.stringify(data.timing));
    return '\uFEFF'+lines.join('\r\n');
  }
  function read(input){
    const text=input.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n').trim();
    const lines=text.split('\n').map(row=>row.trim());
    const titleLine=lines.findIndex((line,i)=>i<=2&&heading.test(line));
    let title='',author='',root=60,meter='4/4',bpm=90,raw='',tab=false;
    const options={};
    if(titleLine<0){
      // Older plain files often state just 1=G. Only take a digit as an
      // octave if the header is on a line of its own, never from the melody.
      const first=/^1\s*=\s*([A-G][♯♭#b]?)([2-7])?$/i.exec(lines[0]);
      const prefix=first||/^1\s*=\s*([A-G][♯♭#b]?)/i.exec(text);
      if(prefix)root=12*(Number(prefix[2]||4)+1)+W.keyNumber(prefix[1]);
      raw=text.slice(prefix?.[0].length||0).trim();
    }else{
      const [,key,oct,time,tempo]=heading.exec(lines[titleLine]);
      root=12*(Number(oct||4)+1)+W.keyNumber(key);
      meter=time;bpm=Number(tempo);
      if(bpm<15||bpm>240)throw Error('速度应为 15 至 240 BPM。');
      if(titleLine===2&&lines[0].startsWith('曲名　')){
        title=lines[0].slice(3);author=lines[1].replace(/^作者(?:　|$)/,'');
      }else if(titleLine===1){
        // The first edition used a single title/author line.
        const items=lines[0].split('　');title=items.shift();author=items.join('　');
      }
      const score=[];
      for(const line of lines.slice(titleLine+1)){
        if(!line||line.startsWith('12 孔 C 调 · '))continue;
        const mark=barLabel.exec(line);
        if(mark){tab=true;score.push(mark[1]+' |');continue;}
        if(/^孔位\s+/.test(line))continue;
        const [label,...rest]=line.split('　'),value=rest.join('　').trim();
        if(label==='同音孔'){
          const pref=Object.keys(prefs).find(p=>prefs[p]===value);
          if(pref)options.instrument={pref,highD:false};
        }else if(label==='12 孔按键吸'){
          if(options.instrument)options.instrument.highD=value==='D7';
        }else if(label==='曲库编号')options.reference=value;
        else if(label==='反复'){
          const range=/^(\d+)\s*[–-]\s*(\d+)/.exec(value);
          if(range)options.repeat=range.slice(1).map(Number);
        }else if(label==='逐音力度')options.velocities=value.split(/\s+/).map(Number);
        else if(label==='演奏时间'){
          try{options.timing=JSON.parse(value);}catch{throw Error('演奏时间数据不完整，请核对文本。');}
        }
        else score.push(line);
      }
      raw=score.join('\n');
    }
    if(raw.length>120000)throw Error('简谱过长，请分段导入。');
    const name=tab?'口琴孔位与简谱':'文本简谱';
    let source=tab?'按简谱行读取，已按当前音位重新计算吹吸和按键。':'从简谱文本导入。';
    let extra={};
    if(titleLine>=0){
      const ns=W.parse(raw,root,meter);
      extra=W.picture.extra({...options,root,meter},ns,W.hasPickup(ns,meter));
      if(extra.reference){
        const s=W.scoreReference(extra.reference);
        extra.velocities??=W.rhythm.velocities(s,ns);
        source+='已匹配曲库伴奏。';
      }else if(options.reference){
        source+=W.scoreReference(options.reference)?'旋律已变化，将重新配伴奏。':'原曲库编号已下架，将按本谱重新配伴奏。';
      }
    }
    return {title:title.slice(0,80),author:author.slice(0,80),tracks:[{name,text:raw,bpm,meter,root,source,...extra}]};
  }
  W.textScore={write,read};
})();
