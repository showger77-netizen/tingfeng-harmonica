/* 听风 · pitch and score model. Lengths are quarter-note beats. MIDI 60 = C4. */
(() => {
  'use strict';
  const W = window.Wind = {};
  const keys = ['C','D♭','D','E♭','E','F','F♯','G','A♭','A','B♭','B'];
  const natural = [0,2,4,5,7,9,11];
  const chrom = ['1','#1','2','#2','3','4','#4','5','#5','6','#6','7'];
  const pc = n => (n % 12 + 12) % 12;
  const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
  const limit = (val, fallback, lo, hi) => Number.isFinite(+val) && val!=='' ? clamp(+val,lo,hi) : fallback;
  const keyNumber = name => {
    const m = /^([A-G])([#♯b♭]?)/i.exec(String(name));
    if(!m) throw Error('请使用 C、G、B♭ 等调名。');
    return pc(natural['CDEFGAB'.indexOf(m[1].toUpperCase())] + (m[2] ? 'b♭'.includes(m[2])?-1:1 : 0));
  };
  function pitchName(m) {
    return m === null ? '休止' : ['C','C♯','D','D♯','E','F','F♯','G','G♯','A','A♯','B'][pc(m)] + (Math.floor(m/12)-1);
  }
  function holes(highD = false) {
    const byPitch = {}, byHole = [];
    for(let slide=0; slide<2; slide++) for(let i=0; i<12; i++) for(let draw=0; draw<2; draw++) {
      const midi = highD && slide && i===11 && draw ? 98 :
        60 + 12*Math.floor(i/4) + (draw?[2,5,9,11]:[0,4,7,12])[i%4]+slide;
      const f = {h:i+1, d:!!draw, p:!!slide, midi};
      (byPitch[midi] ??= []).push(f);
      (byHole[i] ??= []).push(f);
    }
    return {byPitch,byHole};
  }
  function fingering(f) { return f ? f.h+' 孔'+(f.d?'吸':'吹')+(f.p?' · 按键':'') : '音域外'; }
  const formatLen = n => {
    const close = x=> Math.abs(x-n)<0.00005;
    if(close(1)) return '';
    if(close(.5)) return '/';
    if(close(.25)) return '//';
    if(close(.125)) return '///';
    for (const a of [1,2,4]) if(close(a/3)) return ':'+a+'/3';
    for (const d of [6,12,24,48]) if(Math.abs(1/d-n)<1e-10) return ':1/'+d;
    return ':'+(+n.toFixed(5));
  };
  function degree(midi,root) {
    if(midi===null) return '0';
    const delta = midi-root;
    const oct = Math.floor(delta/12);
    return chrom[pc(delta)] + (oct<0?',':"'").repeat(Math.abs(oct));
  }
  const asToken = n => (n.meterChange?'['+n.meterChange+'] ':'')+n.degree + formatLen(n.len) + (n.tie?'~':'');
  const serialize = notes => notes.map(n=>asToken(n)+(n.bar?' |':'')).join(' ').trim();
  // The editor selects UTF-16 ranges in the original textarea. Usually NFKC
  // preserves these offsets. Some characters (e.g. ⑫ or 𝟙) change width.
  function sourceSpans(source) {
    const spans=[];
    let start=0;
    for (const ch of source) {
      const end=start+ch.length;
      const size=ch.normalize('NFKC').length;
      for(let i=0;i<size;i++)spans.push([start,end]);
      start=end;
    }
    return spans;
  }
  function parse(source, root=60, meter='4/4', locate=false) {
    if(typeof source!=='string'||source.length>120000) throw Error('请分段输入曲谱。');
    let signature=meter,beats=meterLength(meter),pending='';
    const clean=source.normalize('NFKC').replace(/[’′]/g,"'").replace(/[，、]/g,',')
      .replace(/[♭]/g,'b').replace(/♯/g,'#').replace(/[｜│‖]/g,'|').replace(/[—–]/g,'-');
    const spans=locate&&/[^\x00-\x7F]/.test(source)?sourceSpans(source):null;
    const a=[];
    let pos=0,bar=1,start=0;
    const hasBar=clean.includes('|');
    const tokens=/[|-]|[^\s|-]+/gu;
    tokens.lastIndex=/^\s*1\s*=\s*[A-G][#b]?\s*/i.exec(clean)?.[0].length||0;
    for (const term of clean.matchAll(tokens)) {
      const raw=term[0];
      // A meter applies from this bar until another explicit mark. Short
      // pickups, endings and incomplete transcriptions never imply a change.
      const mark=/^\[((?:[1-9]|10|12)\/[248])\]$/.exec(raw);
      if(mark){
        if(pending||a.length&&!a.at(-1).bar)throw Error('请把拍号放在小节开头，如 | [2/4]。');
        pending=signature=mark[1];beats=meterLength(signature);
        continue;
      }
      if(raw==='|') {
        if(a.length && !a.at(-1).bar) {a.at(-1).bar=true; bar++; start=pos;}
        continue;
      }
      if(raw==='-' && a.length && !a.at(-1).bar) {
        if(a.at(-1).len>=63) throw Error('第 '+bar+' 小节的延音太长。');
        a.at(-1).len++; pos++; continue;
      }
      const multi = /^[0-7]+$/.test(raw);
      for (let j=0, words=multi?[...raw]:[raw]; j<words.length; j++) {
        const word = words[j];
        const match = /^([#b]?)([0-7])([',]*)(\/{1,4}|:\d+(?:\.\d+|\/\d+)?)?([.·]?)(~?)$/.exec(word);
        if(!match) throw Error('第 '+bar+' 小节无法识别「'+word.slice(0,24)+'」。音符之间请留空格。');
        const [,acc,d,marks,mod,dot,tie]=match;
        if(!hasBar && a.length && pos-start>=beats-.0001) {
          a.at(-1).bar=true; bar++; start=pos;
        }
        const oct=[...marks].reduce((v,c)=>v+(c==="'"?1:-1),0);
        const [num,den=1]=(mod||'').slice(1).split('/');
        const len=(!mod?1:mod.startsWith('/') ? 2**-mod.length : +num/+den)*(dot?1.5:1);
        const m=d==='0'?null:root+natural[d-1]+12*oct+(acc==='#'?1:acc?-1:0);
        if(!Number.isFinite(len)||len<1/64||len>64 || Math.abs(oct)>6 || m!==null && (m<0||m>127))
          throw Error('第 '+bar+' 小节的音高或时值超出范围。');
        if(!m && d==='0' && (acc||marks||tie)) throw Error('休止符不能升降、跨八度或连音。');
        const note = {n:+d,acc,oct,degree:acc+d+marks,len,m,tie:!!tie,bar:false,measure:bar,beat:pos,local:pos-start};
        if(locate){
          const begin=term.index+j,end=begin+word.length;
          note.span=spans?[spans[begin][0],spans[end-1][1]]:[begin,end];
        }
        a.push(note);
        if(signature!==meter)a.at(-1).meter=signature;
        if(pending){a.at(-1).meterChange=pending;pending='';}
        if(a.length>5000) throw Error('曲谱超过 5000 个音，请分段导入。');
        pos+=len;
      }
    }
    if(pending)throw Error('拍号后请填写本小节的音符或休止符。');
    if(!a.length) throw Error('请先填入简谱，或选择一份曲谱文件。');
    a.at(-1).bar=true;
    for(let i=0;i<a.length;i++) {
      if(a[i].tie) {
        if(a[i].m!==a[i+1]?.m) throw Error('第 '+a[i].measure+' 小节的 ~ 只能连接两个相同音高。');
        a[i+1].hold=true;
      }
    }
    return a;
  }
  function meterLength(m='4/4') {
    const [n,d]=m.split('/').map(Number);
    if(!n||!d||n>24||n<1||![2,4,8,16].includes(d)) throw Error('不支持这个拍号。');
    return n*4/d;
  }
  // An explicit opening signature overrides the editor's default. A complete
  // short bar in that signature is bar 1, even if the default is longer.
  function hasPickup(notes,meter) {
    const first=notes.find(n=>n.bar);
    return !!first&&first.beat+first.len<meterLength(first.meter||meter)-.001;
  }
  function report(a, meter) {
    const normal=meterLength(meter);
    let b=0;
    const off=[];
    for(const n of a) {
      b+=n.len;
      if(n.bar) {
        const max=n.meter?meterLength(n.meter):normal;
        if(Math.abs(b-max)>.001 && (b>max || (n.measure!==1 && n!==a.at(-1)))) off.push([n.measure,+b.toFixed(3)]);
        b=0;
      }
    }
    return off;
  }
  function fit(notes, highD=false, octaveOnly=false, easy=false) {
    const {byPitch}=holes(highD);
    let best=0,cost=Infinity;
    const tones=notes.filter(n=>n.m!==null);
    const attacks=Math.max(1,tones.filter(n=>!n.hold).length);
    for(let s=-48; s<=48; s++) {
      if(octaveOnly && s%12) continue;
      let v=easy?Math.abs(s)*.001:Math.abs(s)*.1+(s%12===0?0:1.3);
      for(const n of tones) {
        const m=n.m+s, f=byPitch[m]?.[0];
        if(!f) v+=(easy?100000:1000)+Math.max(60-m,m-(highD?98:97),0);
        else if(easy) v+=(!n.hold&&f.p?100:0)+Math.max(0,f.h-8)*.05/attacks;
      }
      if(v<cost) {best=s;cost=v;}
    }
    return best;
  }
  /* Use the unpressed duplicate C nearest the neighbouring notes, or a fixed preference. */
  function arrange(notes, shift, highD, pref='low') {
    const {byPitch}=holes(highD);
    let prev=null;
    return notes.map((note,i)=>{
      const m=note.m===null?null:note.m+shift;
      const opts=byPitch[m]||[];
      let f=opts[0];
      const choices=opts.filter(x=>!x.p);
      if(choices.length>1) {
        if(pref==='high') f=choices.at(-1);
        if(pref==='near') {
          const next=byPitch[notes[i+1]?.m==null?null:notes[i+1].m+shift]?.[0];
          const score=x=>Math.abs((prev||x).h-x.h)+Math.abs((next||x).h-x.h);
          f=choices.reduce((a,b)=>score(a)<=score(b)?a:b);
        }
      }
      if(note.hold && prev?.midi===m) f=prev;
      prev=f;
      return {...note,m,f,opts};
    });
  }
  // Align arbitrary MIDI events with the bar grid, preserving notes that cross bar lines.
  function fromEvents(events,root=60,meter='4/4',pickup=0,changes=[]) {
    let signature=meter,bar=pickup || meterLength(meter), t=0,elapsed=0,k=0,pending='';
    const result=[];
    function nextBar(){
      if(result.length)result.at(-1).bar=true;
      elapsed+=t;t=0;
      while(k<changes.length&&changes[k].at<=elapsed+.00001){
        const next=changes[k++].meter;
        if(next!==signature)pending=signature=next;
      }
      bar=meterLength(signature);
    }
    function add(m,len) {
      while(len>.00001) {
        if(result.length>=5000) throw Error('音符太多，请缩短选区。');
        if(k<changes.length&&changes[k].at<elapsed+bar-.00001){
          if(changes[k].at<=elapsed+t+.00001){nextBar();continue;}
          bar=changes[k].at-elapsed;
        }
        let take=Math.min(bar-t,len);
        if(take<1/64 && take>0) {
          if(result.length && !result.at(-1).bar) result.at(-1).len+=take;
          t+=take;len-=take;
          if(t>=bar-.00001)nextBar();
          continue;
        }
        let n={degree:degree(m,root),len:take,bar:false,tie:m!==null && len-take>=1/64};
        if(pending){n.meterChange=pending;pending='';}
        result.push(n);len-=take;t+=take;
        if(t>=bar-.00001)nextBar();
      }
    }
    for(const e of events) {
      if(e.m!==null && (!Number.isInteger(e.m)||e.m<0||e.m>127) || !Number.isFinite(e.len)||e.len<=0)
        throw Error('文件含有不支持的音高或时值。');
      add(e.m,e.len);
    }
    return serialize(result);
  }
  function toClock(s) {return Math.floor(Math.max(0,s)/60)+':'+String(Math.floor(Math.max(s,0)%60)).padStart(2,'0');}
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const $=id=>document.getElementById(id);
  Object.assign(W,{$,keys,natural,chrom,pc,clamp,limit,esc,keyNumber,pitchName,holes,fingering,degree,parse,serialize,asToken,formatLen,meterLength,hasPickup,report,fit,arrange,fromEvents,toClock});
})();
