/* Offline title index and selected manuscripts, with pinned mirrors for cache misses. */
(() => {
  'use strict';
  const W=window.Wind;
  const info=W.jpIndex;
  const normalize=t=>String(t||'').normalize('NFKC').toLowerCase().replace(/[\s._\-·《》、，,（）()【】]/gu,'');
  let cache,offlineMap,offlineTask;
  const index=()=>cache??=inflate();
  async function unpack(data){
    const bytes=Uint8Array.from(atob(data),c=>c.charCodeAt(0));
    const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    return new Response(stream).json();
  }
  async function offlineScores(){
    if(offlineMap)return offlineMap;
    const pack=W.cachedDrafts;
    if(!pack?.data||pack.revision!==info?.revision||!window.DecompressionStream)return;
    // A missing or damaged optional pack must not disable the network reader.
    offlineTask??=unpack(pack.data).then(obj=>{
      const entries=Object.entries(obj);
      if(entries.length!==pack.count||entries.some(([,v])=>typeof v!=='string'))return new Map();
      return new Map(entries);
    }).catch(()=>new Map());
    const map=await offlineTask;
    return offlineMap??=map;
  }
  const hasOffline=filename=>offlineMap?.has(filename)??false;
  const zeroSlide=new Set(W.cachedDrafts?.zeroSlide);
  const isZeroSlide=idOrFilename=>zeroSlide.has(idOrFilename);
  // Simulate an absent pack for the lifetime of this isolated test page.
  function clearOfflineCache(){offlineMap=new Map();offlineTask=null;}
  async function editions(title){
    const key=normalize(title);
    if(!key)return [];
    const matches=(await index()).filter(r=>r.key===key)
      .sort((a,b)=>a.grade-b.grade||b.notes-a.notes);
    const distinct=new Map();
    for(const r of matches){
      if(!distinct.has(r.filename))distinct.set(r.filename,r);
      if(distinct.size===8)break;
    }
    return [...distinct.values()];
  }
  const names=new Map([
    ['稻香','周杰伦 jaychou'],['起风了','买辣椒也用券 吴青峰'],['千千阙歌','陈慧娴'],
    ['后来','刘若英'],['一路生花','温奕心'],['孤勇者','陈奕迅 easonchan'],['青花瓷','周杰伦 jaychou'],
    ['海阔天空','beyond 黄家驹'],['突然的自我','伍佰'],['红色高跟鞋','蔡健雅'],['如愿','王菲'],
    ['风之甬道','久石让 龙猫'],['菊次郎的夏天','久石让 summer'],['天空之城','久石让 laputa']
  ]);
  async function inflate(){
    if(!info?.data)throw Error('未找到中文谱稿索引，请检查网页文件是否完整。');
    if(!window.DecompressionStream)throw Error('当前浏览器无法打开压缩索引，请更新 Chrome、Edge 或 Safari。');
    const [py,rows]=await unpack(info.data);
    const toPinyin=s=>{
      let words='',initials='';
      for(const c of s){const p=py[c]||c;words+=p;initials+=p[0];}
      return words+' '+initials;
    };
    const result=[],byTitle=new Map();
    for(const [title,artist,filename,notes,grade,alias] of rows){
      const ordinal=(byTitle.get(title)||0)+1;byTitle.set(title,ordinal);
      const key=normalize(title),by=normalize(artist);
      const tag=normalize([artist,alias,names.get(title)].join(' '));
      result.push({title,artist,filename:filename||title,notes,grade,ordinal,key,tag,by,latin:toPinyin(key)+' '+toPinyin(by)});
    }
    return result;
  }
  async function search(query){
    const terms=String(query||'').trim().split(/\s+/u).map(normalize).filter(Boolean);
    if(!terms.length)return [];
    const rows=await index();
    const q=terms.join('');
    const hits=[];
    for(const r of rows) {
      if(!terms.every(t=>r.key.includes(t)||r.tag.includes(t)||r.latin.includes(t)) && !r.key.includes(q))continue;
      const rank=r.key===q?0:r.key.startsWith(q)?1:r.key.includes(q)?2:r.by===q?3:r.latin.split(' ').includes(q)?4:5;
      hits.push({r,rank});
    }
    return hits.sort((a,b)=>a.rank-b.rank||a.r.grade-b.r.grade||a.r.key.length-b.r.key.length).map(a=>a.r);
  }

  // Suggest a second, explicitly labelled reading when OCR has misplaced octave dots.
  // Every choice preserves the pitch class. Prefer a small number of edits to isolated jumps.
  function smooth(events){
    const voiced=events.filter(e=>e.m!=null);
    let states=[];
    for(const [i,n] of voiced.entries()){
      const next=[];
      for(let m=60+W.pc(n.m);m<=97;m+=12){
        const distance=Math.abs(m-n.m)/12;
        let best=Infinity,prev;
        for(const s of states){
          const d=Math.abs(s.m-m);
          const cost=s.cost+.026*d+Math.max(0,d-7)**2*.19;
          if(cost<best){prev=s;best=cost;}
        }
        next.push({m,cost:(i?best:0)+distance*1.15+.01*Math.abs(m-73),prev});
      }
      states=next;
    }
    let path=states.reduce((a,b)=>a.cost<b.cost?a:b),changed=0;
    const out=events.map(e=>({...e}));
    for(let i=out.length-1;i>=0;i--)if(out[i].m!==null){
      if(out[i].m!==path.m)changed++;
      out[i].m=path.m;path=path.prev;
    }
    return {events:out,changed};
  }
  const lengths={c:1,q:.5,s:.25,d:.125,h:.0625};
  const sectionNames={'score':'旋律','intro':'前奏','outro':'尾奏','verse':'主歌','pre-chorus':'前副歌','chorus':'副歌','bridge':'桥段','interlude':'间奏'};
  // The indexed jianpu-db revision contains no tempo marks. Never identify a
  // recording by title alone, or assume an eighth in one edition is an eighth
  // in the other. Work with successive attacks, including the time of rests.
  let byTitle;
  function references(title,artist){
    if(!byTitle){
      byTitle=new Map();
      for(const song of W.library){
        const timing=W.timing.record(song);
        if(!timing||timing[1]==='estimate')continue;
        const key=normalize(song.name);
        if(!byTitle.has(key))byTitle.set(key,[]);
        byTitle.get(key).push(song);
      }
    }
    const by=normalize(artist);
    return (byTitle.get(normalize(title))||[]).filter(s=>!by||normalize(s.author)===by);
  }
  const attack=n=>n.m!=null&&!n.hold;
  function motifs(line,visit){
    // A transposition and the common misplaced OCR octave dots do not affect
    // pitch-class intervals. Require at least three pitches in each window.
    for(let i=0;i+6<line.length;i++){
      let mask=1,key=0,times=[];
      for(let j=i+1;j<=i+6;j++){
        const pc=W.pc(line[j].m-line[i].m);
        mask|=1<<pc;key=12*key+pc;
        times.push(Math.round((line[j].beat-line[i].beat)*192));
      }
      const others=mask&~1;
      if(others&(others-1))visit(key,times,i,W.pc(line[i].m));
    }
  }
  function matchedTempo(song,line){
    const ref=W.parse(song.src,song.root,song.meter).filter(attack);
    const index=new Map();
    motifs(ref,(key,times,i,pc)=>{
      if(!index.has(key))index.set(key,new Map());
      const pattern=index.get(key);
      if(!pattern.has(pc))pattern.set(pc,new Set());
      pattern.get(pc).add(times.join('/'));
    });
    const [beats,seconds]=W.timing.record(song)[2].at(-1);
    const groups=new Map(),observed=new Uint16Array(12);
    motifs(line,(key,times,i,pc)=>{
      for(const [pitch,rhythms] of index.get(key)||[]){
        const shift=W.pc(pc-pitch);
        observed[shift]++;
        for(const ratio of [1,.5,2]){
          const timeKey=times.map(n=>n/ratio).join('/');
          if(!rhythms.has(timeKey))continue;
          const id=ratio+'/'+shift;
          if(!groups.has(id))groups.set(id,{end:0,notes:0,windows:0,keys:new Set(),patterns:new Set(),
            shift,ratio,tempo:60*beats*ratio/seconds});
          const group=groups.get(id);
          // Overlapping windows count each matched attack only once.
          group.notes+=i+7-Math.max(i,group.end);group.end=i+7;group.keys.add(key);
          group.patterns.add(timeKey);group.windows++;
        }
      }
    });
    const votes=[...groups.values()].sort((a,b)=>b.notes-a.notes);
    const best=votes[0];
    if(!best||best.keys.size<5||best.patterns.size<2||best.tempo<30||best.tempo>240)return;
    // Doubling a rate on weak evidence is especially harmful for practice.
    const fast=best.ratio===2||best.tempo>120;
    if(best.notes<Math.max(12,Math.min(26,line.length*.65),line.length*(fast?.27:.14))||
       best.windows<observed[best.shift]*(fast?.35:.15))return;
    // A shorter section with distinct rhythmic figures at another scale
    // can be hidden by a repeated chorus. Never speed that section up.
    const conflicts=votes.filter(v=>v.ratio!==best.ratio&&(v.notes*2.5>=best.notes||
      v.shift===best.shift&&v.keys.size>=5&&v.patterns.size>=2));
    if(conflicts.length)return {limit:Math.min(best.tempo,...conflicts.map(v=>v.tempo))};
    return {...best,song};
  }
  function draftTempo(title,artist,fields,notes,meter){
    const length=notes.at(-1).beat+notes.at(-1).len;
    function at(tempo,kind,description){
      const bpm=Math.round(tempo);
      return {bpm,timing:[bpm,kind,[[0,0],[length,length*60/tempo]]],description};
    }
    // Hand-edited local files may include a quarter-note tempo in their header.
    const mark=/^(?:♩\s*=\s*)?(\d{2,3}(?:\.\d+)?)\s*(?:BPM)?$/i.exec(fields.bpm||fields.tempo||'');
    if(mark&&+mark[1]>=30&&+mark[1]<=240)return at(+mark[1],'score','原稿标速 '+mark[1]+' BPM。');
    const candidates=references(title,artist);
    let limit=Infinity;
    if(candidates.length){
      const line=notes.filter(attack);
      const hits=candidates.map(song=>matchedTempo(song,line)).filter(Boolean);
      if(hits.length===1&&hits[0].song){
        const {tempo,ratio,song}=hits[0];
        const amount=ratio===1?'':ratio===2?'本稿时值为参考谱的两倍，已换算。':'本稿时值为参考谱的一半，已换算。';
        return at(tempo,'related','同曲参考 · 与'+song.author+'的《'+song.name+'》多处旋律和节奏相符。'+
          amount+'按约 '+Math.round(tempo)+' BPM 试奏，未逐拍对齐。');
      }
      if(hits.length)limit=Math.min(...hits.map(h=>h.limit??h.tempo));
    }
    const slow=Math.max(30,Math.min(Math.floor(limit),W.rhythm.analyze(notes,meter,84).suggested));
    const why=Number.isFinite(limit)?'不同段落或版本的速度依据有冲突，':'原稿未标速度，';
    return at(slow,'estimate','速度待核 · '+why+'暂按短音密度建议 '+slow+' BPM 慢练。可修改 BPM 后试听。');
  }
  function read(text,record=null) {
    if(typeof text!=='string'||text.length>120000)throw Error('谱稿内容为空或太长，请分段导入。');
    const parts=text.replace(/\r/g,'').split(/^%--+[ \t]*$/m);
    if(parts.length!==2)throw Error('没有找到简谱数据库的谱面分隔符。');
    const fields=Object.fromEntries([...parts[0].matchAll(/^([A-Za-z_]+)=(.*)$/gm)].map(m=>[m[1],m[2].trim()]));
    const title=String(fields.title||record?.title||'简谱转写').slice(0,80);
    const author=String(fields.artist||record?.artist||fields.tagroute?.match(/歌手\/([^,/]+)/)?.[1]||'').trim().slice(0,80);
    if(record&&normalize(record.title)!==normalize(title))throw Error('在线曲名与索引不符，请换一个版本。');
    const sections=parts[1].split('%END')[0].replace(/^%.*$/gm,'').split(/\bNextScore\b/);
    let meter='4/4',tracks=[];
    for(const [idx,section] of sections.entries()){
      const label=section.match(/^subtitle=(.*)$/m)?.[1]?.trim()||'score';
      const clean=section.replace(/^[A-Za-z_]+=.*/gm,'').trim();
      let keep=false,prev=1,tie=false,unknown=0,nonpitched=0,broken=0,voiced=0;
      const notes=[];
      for(const token of clean.split(/\s+/)){
        if(!token||['|','(',')'].includes(token))continue;
        if(token==='KeepLength'){keep=true;continue;}
        if(/^([2-9]|10|12)\/[248]$/.test(token)){meter=token;continue;}
        if(token==='~'){tie=true;continue;}
        if(token==='-'){
          if(notes.length && notes.at(-1).len<48)notes.at(-1).len++;
          else notes.push({m:null,len:1});
          continue;
        }
        const a=/^([cqsdh]?)([#b,']*)([0-7x])([#b,']*)([cqsdh]?)(\.{0,2})$/.exec(token);
        if(!a){unknown++;continue;}
        const marks=a[2]+a[4],d=a[3];
        const base=lengths[a[1]||a[5]]||(keep?prev:1);prev=base;
        let len=base*[1,1.5,1.75][a[6].length],m=null;
        if(d==='x')nonpitched++;
        if(d!=='0'&&d!=='x'){
          if(marks.length>6)throw Error('八度标记过多，请核实原稿。');
          m=60+W.natural[Number(d)-1];
          for(const c of marks)m+=c==="'"?12:c===','?-12:c==='#'?1:-1;
          if(m<0||m>127)throw Error('谱稿中有无法转换的八度标记。');
          voiced++;
        }
        if(tie&&m!==null&&notes.at(-1)?.m===m)notes.at(-1).len+=len;
        else {if(tie)broken++;notes.push({m,len});}
        tie=false;
      }
      if(!voiced)continue;
      if(unknown>0)throw Error('这份谱有 '+unknown+' 处暂不支持的记号。请换一版或导入原图。');
      const shift=W.fit(notes,false,true),root=W.clamp(60+shift,48,84);
      const events=notes.map(n=>({len:n.len,m:n.m===null?null:n.m+shift}));
      const name=(sectionNames[label]||label)+(sections.length>1?' '+(idx+1):'');
      const source=(record?'jianpu-db · '+(fields.source||record.filename)+' · 版本 '+record.ordinal:'本机简谱文件')+
        (fields.status==='ocr'?' · 图片识别稿，音高与时值需核对。':' · 请核对原稿。')+
        '按 1=C 读谱，按拍号重新分小节。'+(nonpitched?nonpitched+' 个无音高记号按休止处理。':'')+
        (broken?broken+' 处连音的音高不一致，已分开。':'')+(record?.grade===2?'八度跳动较多，请核对高低音点。':'');
      let pace;
      function track(e,caption,note){
        const src=W.fromEvents(e,root,meter);
        const parsed=W.parse(src,root,meter);
        // The octave-only suggestion leaves the exact time grid unchanged.
        const {bpm,timing,description}=pace??=draftTempo(title,author,fields,parsed,meter);
        const range=parsed.filter(n=>n.m!==null&&(n.m<60||n.m>97)).length;
        return {name:name+' · '+caption,root,bpm,timing,meter,text:src,source:description+source+note+(range?' 有 '+range+' 个音超出琴的音域。':'')};
      }
      const direct=track(events,'原稿八度','');
      const fixed=smooth(events);
      const out=events.some(n=>n.m!==null&&(n.m<60||n.m>97));
      if(fixed.changed && (record?.grade===2||out||fixed.changed>=3)){
        const variant=track(fixed.events,'八度建议版（调整 '+fixed.changed+' 个音）',' 根据相邻音试调了 '+fixed.changed+' 个音的八度，请试听。');
        tracks.push(...(out?[variant,direct]:[direct,variant]));
      }else tracks.push(direct);
    }
    if(!tracks.length)throw Error('没有读取到有效旋律。请尝试其它版本。');
    return {title,author,tracks};
  }
  function urls(item){
    if(!item?.filename||/[\\/\x00-\x1f]/.test(item.filename))throw Error('曲谱文件名无效。');
    const path=info.revision+'/scores/'+encodeURIComponent(item.filename)+'.txt';
    return [
      'https://raw.githubusercontent.com/Francium-223/jianpu-db/'+path,
      'https://fastly.jsdelivr.net/gh/Francium-223/jianpu-db@'+path,
      'https://gcore.jsdelivr.net/gh/Francium-223/jianpu-db@'+path
    ];
  }
  const url=item=>urls(item)[0];
  async function fetchScore(record,signal,deps={}){
    if(signal?.aborted)throw new DOMException('已取消。','AbortError');
    if(!deps.fresh&&!deps.fetch){
      const local=(await offlineScores())?.get(record?.filename);
      if(signal?.aborted)throw new DOMException('已取消。','AbortError');
      if(local)return read(local,record);
    }
    const request=deps.fetch||fetch,sources=urls(record);
    return new Promise((resolve,reject)=>{
      const pending=new Map();
      let next=0,hedge,done=false;
      function finish(error,score){
        if(done)return;
        done=true;
        clearTimeout(hedge);
        signal?.removeEventListener('abort',stop);
        for(const [ctrl,timer] of pending){
          clearTimeout(timer);ctrl.abort();
        }
        pending.clear();
        if(error)reject(error);else resolve(score);
      }
      const stop=()=>finish(new DOMException('已取消。','AbortError'));
      signal?.addEventListener('abort',stop,{once:true});
      function retire(ctrl){
        clearTimeout(pending.get(ctrl));
        return pending.delete(ctrl);
      }
      function retry(ctrl){
        if(!retire(ctrl))return;
        ctrl.abort();
        if(next<sources.length)launch();
        else if(!pending.size)finish(Error('无法从源站或镜像读取谱稿。请检查网络后重试，或导入自己的谱图或音频。'));
      }
      async function launch(){
        clearTimeout(hedge);
        const path=sources[next++],ctrl=new AbortController();
        pending.set(ctrl,setTimeout(()=>retry(ctrl),deps.timeoutMs??4200));
        if(next<sources.length)hedge=setTimeout(launch,deps.hedgeMs??900);
        let text;
        try{
          const response=await request(path,{redirect:'error',credentials:'omit',referrerPolicy:'no-referrer',signal:ctrl.signal});
          if(!pending.has(ctrl))return;
          if(response.status===404)return finish(Error('未找到该谱稿（404），请改选其他版本。'));
          if(!response.ok)return retry(ctrl);
          text=await response.text();
        }catch{return retry(ctrl);}
        if(!retire(ctrl))return;
        // Every mirror serves the same pinned revision. A parse error is definitive.
        try{finish(null,read(text,record));}catch(error){finish(error);}
      }
      launch();
    });
  }
  W.drafts={index,search,read,url,urls,fetchScore,editions,offlineScores,hasOffline,isZeroSlide,clearOfflineCache,
    titles:info?.titles||0,entries:info?.entries||0};
})();
