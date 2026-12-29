/* Print the same engraved glyphs as a standalone PNG. A standard, uncompressed
   UTF-8 iTXt chunk stores *one* score, never the library or practice history. */
(() => {
  'use strict';
  const W=window.Wind;
  const enc=new TextEncoder(),dec=new TextDecoder('utf-8',{fatal:true});
  const signature=[137,80,78,71,13,10,26,10],tag=enc.encode('Wind12\0\0\0\0\0');
  const limit=512*1024;
  const crcTable=Uint32Array.from({length:256},(_,v)=>{
    for(let i=0;i<8;i++)v=v&1?0xedb88320^(v>>>1):v>>>1;
    return v;
  });
  function crc(bytes){
    let v=0xffffffff;
    for(const b of bytes)v=crcTable[(v^b)&255]^(v>>>8);
    return (v^0xffffffff)>>>0;
  }
  function attach(blob,info){
    const json=enc.encode(JSON.stringify(info)),size=tag.length+json.length;
    if(size>limit)throw Error('曲谱数据太大，请分段保存。');
    const block=new Uint8Array(size+12),view=new DataView(block.buffer);
    view.setUint32(0,size);
    block.set(enc.encode('iTXt'),4);block.set(tag,8);block.set(json,8+tag.length);
    view.setUint32(size+8,crc(block.subarray(4,size+8)));
    return new Blob([blob.slice(0,-12),block,blob.slice(-12)],{type:'image/png'});
  }
  const validPref=v=>['near','low','high'].includes(v);
  function extra(song,ns,pickup){
    const out={};
    const timing=W.timing.validate(song.timing,ns);
    if(timing)out.timing=timing;
    const velocities=W.rhythm.velocities(song,ns);
    if(velocities)out.velocities=velocities;
    if(validPref(song.instrument?.pref)&&typeof song.instrument.highD==='boolean')
      out.instrument={pref:song.instrument.pref,highD:song.instrument.highD};
    const r=song.repeat;
    if(Array.isArray(r)&&r.length===2&&r.every(Number.isInteger)&&r[0]>0&&r[1]>r[0]&&r[1]<ns.at(-1).measure-Number(pickup))
      out.repeat=r.slice();
    // A title or an imported id alone must never select a different song's band.
    const original=song.reference&&W.scoreReference(song.reference);
    if(original&&original.meter===song.meter){
      const raw=W.parse(original.src,original.root,original.meter);
      const delta=song.root-original.root;
      if(raw.length===ns.length&&raw.every((a,i)=>{
        const b=ns[i];
        return (a.m===null?b.m===null:b.m===a.m+delta)&&a.tie===b.tie&&a.bar===b.bar&&a.meter===b.meter&&Math.abs(a.len-b.len)<.00001;
      }))out.reference=original.id;
    }
    return out;
  }
  function validate(s){
    if(!s||s.version!==1||typeof s.name!=='string'||!s.name.trim()||typeof s.author!=='string'||
      !Number.isInteger(s.root)||s.root<36||s.root>107||!Number.isFinite(s.bpm)||s.bpm<15||s.bpm>240||
      typeof s.meter!=='string'||!/^([1-9]|10|12)\/[248]$/.test(s.meter)||typeof s.src!=='string')throw Error();
    const ns=W.parse(s.src,s.root,s.meter);
    const pickup=W.hasPickup(ns,s.meter);
    const pageCount=Number.isInteger(s.pageCount)&&s.pageCount>0&&s.pageCount<501?s.pageCount:1;
    const {reference,repeat,velocities,instrument,root,meter}=s;
    return {name:s.name.trim().slice(0,80),author:s.author.trim().slice(0,80),src:s.src,
      bpm:s.bpm,root,meter,pickup,pageCount,count:ns.length,
      ...extra({reference,repeat,velocities,instrument,root,meter,timing:s.timing},ns,pickup)};
  }
  async function read(file){
    const magic=new Uint8Array(await file.slice(0,8).arrayBuffer());
    if(file.size>32*1024*1024||!signature.every((v,i)=>magic[i]===v))return null;
    const buf=new Uint8Array(await file.arrayBuffer()),view=new DataView(buf.buffer);
    const invalid=()=>new Error('图片内的曲谱数据损坏或版本不兼容。请使用原始 PNG，或将谱面截图后识别。');
    let header=false,image=false,score=null;
    for(let i=8,count=0;i+12<=buf.length&&count++<12000;){
      const size=view.getUint32(i),type=view.getUint32(i+4),end=i+8+size;
      const embedded=type===0x69545874&&tag.every((v,k)=>v===buf[i+8+k]);
      if(end+4>buf.length){if(embedded)throw invalid();break;}
      if(i===8&&type===0x49484452&&size===13)
        header=!!view.getUint32(i+8)&&!!view.getUint32(i+12)&&crc(buf.subarray(i+4,end))===view.getUint32(end);
      if(type===0x49444154&&size>0)image=true;
      if(type===0x49454e44){
        if(score&&(!header||!image||size!==0||crc(buf.subarray(i+4,end))!==view.getUint32(end)))throw invalid();
        return score;
      }
      if(embedded){
        try{
          if(score||size<=tag.length||size>limit||crc(buf.subarray(i+4,end))!==view.getUint32(end))throw Error();
          score=validate(JSON.parse(dec.decode(buf.subarray(i+8+tag.length,end))));
        }catch{throw invalid();}
      }
      i=end+4;
    }
    if(score)throw invalid();
    return null;
  }
  const ink='#172f2c',forest='#10584b',orange='#db5a19',gray='#516d65',light='#d6e1dc';
  const sans='Arial, "Microsoft YaHei", "PingFang SC", sans-serif';
  function drawLine(ctx,x,y,u,v,color=light,width=1){
    ctx.strokeStyle=color;ctx.lineWidth=width;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(u,v);ctx.stroke();
  }
  function label(ctx,s,x,y,size,color=ink,weight=500,align='left',max=900){
    ctx.font=weight+' '+size+'px '+sans;
    ctx.fillStyle=color;ctx.textAlign=align;ctx.fillText(s,x,y,max);
  }
  function row(ctx,svg){
    ctx.lineCap=ctx.lineJoin='round';
    for(const el of svg.querySelectorAll('g[pointer-events="none"] :is(path,circle,text)')){
      const get=k=>+el.getAttribute(k),has=k=>el.classList.contains(k);
      const special=has('press-path')||has('hole')||has('ring');
      const color=has('press-path')?orange:special?forest:has('bar-count')?gray:has('staff-line')?'#6b7d77':
        has('divider')?'#9faea9':has('rest')?'#758781':ink;
      ctx.globalAlpha=special&&el.parentNode.classList.contains('held')?.62:1;
      if(el.localName==='text'){
        ctx.font=(has('music')?'400 ':'500 ')+get('font-size')+'px '+(has('music')?'Bravura':sans);
        ctx.textAlign=el.getAttribute('text-anchor')==='middle'?'center':'left';
        ctx.fillStyle=color;ctx.fillText(el.textContent,get('x'),get('y'));continue;
      }
      const path=el.localName==='circle'?new Path2D():new Path2D(el.getAttribute('d'));
      if(el.localName==='circle')path.arc(get('cx'),get('cy'),get('r'),0,Math.PI*2);
      if(has('line')||has('press-path')){
        ctx.lineWidth=has('press-path')?2.6:get('stroke-width')||1;ctx.strokeStyle=color;ctx.stroke(path);
      }else{ctx.fillStyle=color;ctx.fill(path);}
    }
    ctx.globalAlpha=1;
  }
  const foot=65,gap=14;
  const modeNames={all:'五线谱 · 简谱 · 孔位',staff:'五线谱 · 孔位',number:'简谱 · 孔位',tab:'孔位谱'};
  function wrap(ctx,value,width,size,weight){
    ctx.font=weight+' '+size+'px '+sans;
    const lines=[];
    let line='';
    function add(token){
      if(line&&ctx.measureText(line+token).width>width){
        lines.push(line.trimEnd());line='';
      }
      line+=line?token:token.trimStart();
    }
    for(const word of value.match(/[A-Za-z0-9_’'-]+|./gu)||[]){
      if(ctx.measureText(word).width>width){for(const ch of word)add(ch);}
      else add(word);
    }
    if(line)lines.push(line);
    return lines;
  }
  function layout(data){
    // A phone chart has fewer columns. A downloaded image fitted to the screen
    // can then show 12-pixel hole numbers without needing horizontal panning.
    const compact=window.innerWidth<=690;
    const width=compact?W.clamp(Math.round(window.innerWidth*1.32),450,790):960;
    const pad=compact?18:42,space=width-2*pad-(compact?17:226);
    const ctx=document.createElement('canvas').getContext('2d');
    let size=compact?26:29,title=wrap(ctx,data.name,space,size,700);
    if(title.length>2){size=22;title=wrap(ctx,data.name,space,size,700);}
    const author=wrap(ctx,data.author||'我的曲谱',space,15,500);
    const offset=compact?29:0,byline=offset+81+(title.length-1)*(size+7);
    const top=byline+(author.length-1)*21+19;
    return {compact,width,pad,space,title,author,size,offset,byline,top,head:top+(compact?109:73)};
  }
  function header(ctx,s,mode,layout){
    const {compact,width,pad,space,title,author,size,offset,byline,top}=layout;
    ctx.fillStyle=forest;ctx.fillRect(pad,offset+30,5,top-offset-47);
    title.forEach((line,i)=>label(ctx,line,pad+17,offset+54+i*(size+7),size,ink,700,'left',space));
    author.forEach((line,i)=>label(ctx,line,pad+18,byline+i*21,15,gray,500,'left',space));
    if(compact){
      label(ctx,'听风   /   12 孔 C 调半音阶口琴',pad,31,14,forest,600);
      label(ctx,modeNames[mode],width-pad,31,13,gray,500,'right');
    }else{
      label(ctx,'听风   /   12 孔半音阶口琴',width-pad,47,15,forest,600,'right');
      label(ctx,'C 调口琴     '+modeNames[mode],width-pad,77,13,gray,500,'right');
    }
    ctx.fillStyle='#eff6f2';ctx.beginPath();
    if(ctx.roundRect)ctx.roundRect(pad,top,width-2*pad,compact?87:50,9);
    else ctx.rect(pad,top,width-2*pad,compact?87:50);
    ctx.fill();
    const baseline=top+(compact?26:31);
    label(ctx,'1 = '+W.pitchName(s.root),pad+18,baseline,16,ink,600);
    label(ctx,s.meter,compact?width/2:pad+127,baseline,16,ink,600,compact?'center':'left');
    label(ctx,(+s.bpm.toFixed(2))+' BPM',compact?width-pad-18:pad+201,baseline,16,ink,600,compact?'right':'left');
    if(compact)drawLine(ctx,pad+15,top+37,width-pad-15,top+37,'#c6d8cc');
    else drawLine(ctx,372,top+12,372,top+38,'#c6d8cc');
    const keyY=top+(compact?61:25),xs=compact?[pad+26,pad+99,pad+171]:[408,505,604];
    for(const [k,t]of ['吹','吸','按键'].entries()){
      const x=xs[k],y=k===2?keyY-6:keyY;
      label(ctx,'3',x,y+5,16,forest,600,'center');
      if(k===1){ctx.lineWidth=1.6;ctx.strokeStyle=forest;ctx.beginPath();ctx.arc(x,y,11.8,0,Math.PI*2);ctx.stroke();}
      if(k===2){
        ctx.lineCap='round';
        drawLine(ctx,x,y+22,x,y+11,orange,2.2);
        for(const d of [-1,1])drawLine(ctx,x,y+11,x+4*d,y+15,orange,2.2);
      }
      label(ctx,t,x+21,keyY+5,14,ink);
    }
    label(ctx,'–  休止     ⌒  保持',width-pad-20,keyY+5,14,gray,500,'right');
  }
  function footer(ctx,page,total,height,s,{compact,width,pad}){
    drawLine(ctx,pad,height-50,width-pad,height-50);
    const note=s.instrument.highD?'12 孔按键吸 D7':'常规 Solo 音位';
    label(ctx,note+(compact?'  ·  浅色延续上音  ·  × 超出音域':'     ·     浅色孔位延续上音     ·     × 超出音域'),pad,height-23,12,gray);
    label(ctx,'听风口琴      '+page+' / '+total,width-pad,height-23,13,forest,600,'right');
  }
  function metadata(song,ns,opt){
    let root=opt.root,src=W.serialize(ns);
    if(ns.some(n=>n.m!=null&&(n.m<0||n.m>127)))throw Error('移调后有音超过 MIDI 范围，请先在「移调」中适配音域。');
    if(root<36||root>107){
      root=60+W.pc(root);
      src=W.serialize(ns.map(n=>({...n,degree:W.degree(n.m,root)})));
    }
    const info={version:1,name:song.name,author:song.author||'',meter:opt.meter,bpm:opt.bpm,root,src,
      reference:song.user?song.reference:song.id,repeat:opt.repeat||undefined,timing:W.timing.forExport(song,ns,opt.bpm),
      instrument:{pref:opt.pref||'low',highD:!!opt.highD},velocities:W.rhythm.velocities(song,ns)};
    validate(info);
    return info;
  }
  async function prepare(song,ns,opt){
    const data=metadata(song,ns,opt),mode=opt.mode||'all';
    if(mode==='staff'||mode==='all'){
      const fonts=await document.fonts.load('36px Bravura');
      if(!fonts.length)throw Error('五线谱字体尚未加载，请刷新后重试。');
    }
    const printed={...data,meter:ns[0].meter||data.meter,
      author:song.versionLabel?data.author+' · '+song.versionLabel+'改编':data.author};
    const paper=layout(printed),{width,pad,head}=paper;
    const el=document.createElement('div');
    const notes=data.root===opt.root?ns:W.arrange(W.parse(data.src,data.root,data.meter),0,opt.highD,opt.pref);
    W.score.render(el,notes,{...opt,root:data.root,mode,width:width-pad*2,zoom:100,a:null,b:null});
    const pages=[];
    for(const system of el.children){
      const h=system.viewBox.baseVal.height;
      let last=pages.at(-1);
      if(!last||last.height+gap+h>10500){last={rows:[],height:head+foot};pages.push(last);}
      last.rows.push(system);last.height+=gap+h;
    }
    // Avoid a nearly empty last image and an oversized first image on phones.
    for(let i=pages.length-1;i>0;i--){
      const prev=pages[i-1],next=pages[i];
      while(prev.rows.length>1){
        const h=prev.rows.at(-1).viewBox.baseVal.height+gap;
        if(prev.height-next.height<2*h)break;
        next.rows.unshift(prev.rows.pop());prev.height-=h;next.height+=h;
      }
    }
    async function page(index=0){
      if(!Number.isInteger(index)||!pages[index])throw Error('没有这一页。');
      const {height,rows}=pages[index];
      // Stay inside mobile canvas memory and side limits, even for long charts.
      const scale=Math.min(2.5,Math.sqrt(15000000/(height*width)),15000/height);
      const canvas=document.createElement('canvas');
      canvas.width=Math.ceil(width*scale);canvas.height=Math.min(15000,Math.ceil(height*scale));
      try{
        const ctx=canvas.getContext('2d',{alpha:false});
        if(!ctx)throw Error('浏览器可用内存不足，请关闭闲置标签后重试。');
        ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.scale(scale,scale);
        header(ctx,printed,mode,paper);
        ctx.save();ctx.translate(pad,head);
        for(const svg of rows){row(ctx,svg);ctx.translate(0,svg.viewBox.baseVal.height+gap);}
        ctx.restore();
        footer(ctx,index+1,pages.length,height,data,paper);
        const png=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
        if(!png)throw Error('图片生成失败，可改用打印保存。');
        return attach(png,{...data,page:index+1,pageCount:pages.length});
      }finally{canvas.width=canvas.height=1;}
    }
    return {count:pages.length,page};
  }
  // PNG is already compressed. Store one page at a time, keeping the browser
  // free to release the previous page's canvas before drawing the next one.
  async function bundle(book,name,progress=()=>true){
    const bodies=[],directory=[];
    let offset=0,centralSize=0;
    const date=new Date(),day=((Math.max(1980,date.getFullYear())-1980)<<9)|((date.getMonth()+1)<<5)|date.getDate();
    const time=(date.getHours()<<11)|(date.getMinutes()<<5)|(date.getSeconds()>>1);
    function record(bytes){
      const buf=new Uint8Array(bytes),view=new DataView(buf.buffer);
      return {buf,word:(p,n)=>view.setUint16(p,n,true),int:(p,n)=>view.setUint32(p,n,true)};
    }
    for(let i=0;i<book.count;i++){
      if(!progress(i+1,book.count))return null;
      const img=await book.page(i),size=img.size;
      if(offset+size>240*1024*1024)throw Error('整套图片超过 240 MB，请逐页下载。');
      const check=crc(new Uint8Array(await img.arrayBuffer()));
      const file=enc.encode(W.files.cleanName(name+'-第'+String(i+1).padStart(String(book.count).length,'0')+'页.png'));
      const local=record(30),central=record(46);
      local.int(0,0x04034b50);local.word(4,20);local.word(6,0x800);
      local.word(10,time);local.word(12,day);local.int(14,check);
      local.int(18,size);local.int(22,size);local.word(26,file.length);
      central.int(0,0x02014b50);central.word(4,20);
      central.buf.set(local.buf.subarray(4),6);central.int(42,offset);
      bodies.push(local.buf,file,img);directory.push(central.buf,file);
      offset+=30+file.length+size;centralSize+=46+file.length;
    }
    const end=record(22);
    end.int(0,0x06054b50);end.word(8,book.count);end.word(10,book.count);
    end.int(12,centralSize);end.int(16,offset);
    return new Blob([...bodies,...directory,end.buf],{type:'application/zip'});
  }
  W.picture={prepare,read,extra,metadata,bundle};
})();
