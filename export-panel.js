/* Downloads for one score. A selected loop never silently replaces the full
   written score. Only its WAV and an explicitly requested clip use A–B. */
(() => {
  'use strict';
  const W=window.Wind,{$,icon,esc}=W;
  function slice(song,notes,opt,caption){
    const {a,b}=opt,part=notes.slice(a,b+1).map(n=>({...n}));
    delete part[0].hold;
    // A clip can start halfway through a local meter. Its first bar must
    // inherit the time signature even if the original change was cut away.
    const meter=part[0].meter||opt.meter;
    delete part[0].meterChange;
    part.at(-1).tie=false;part.at(-1).bar=true;
    const all=W.rhythm.velocities(song,notes);
    let velocities;
    if(all){
      let pos=-1;velocities=[];
      for(let j=0;j<=b;j++){
        const n=notes[j];
        if(n.m==null)continue;
        if(!n.hold)pos++;
        if(j>=a&&(j===a||!n.hold))velocities.push(all[pos]);
      }
    }
    const suffix=' · '+caption;
    const selected={name:song.name.slice(0,80-suffix.length)+suffix,author:song.author,versionLabel:song.versionLabel,
      src:W.serialize(part),meter,bpm:opt.bpm,root:opt.root,velocities,user:true};
    const data=W.timing.forExport(song,notes,opt.bpm);
    if(data)selected.timing=[data[0],data[1],W.timing.cut(data[2],part[0].beat,part.at(-1).beat+part.at(-1).len)];
    if(part.some(n=>n.m!=null&&(n.m<0||n.m>127)))throw Error('选段有音超出范围，请先移调。');
    const ns=W.arrange(W.parse(selected.src,opt.root,meter),0,opt.highD,opt.pref);
    // Retain the original printed bar numbers. Re-importing a clipped image
    // starts a new standalone song with no ties back into the omitted phrase.
    for(let i=0;i<ns.length;i++)ns[i].measure=part[i].measure;
    return {song:selected,notes:ns,options:{...opt,meter,repeat:null,a:null,b:null}};
  }
  function open(song,notes,opt,player,backup,remove){
    const hasAB=Number.isInteger(opt.a)&&Number.isInteger(opt.b);
    const num=n=>n.measure-Number(!!opt.pickup);
    const from=hasAB&&num(notes[opt.a]),to=hasAB&&num(notes[opt.b]);
    const label=!hasAB?'':from===0?(to?'弱起至第 '+to+' 小节':'弱起'):'第 '+from+(to===from?'':'–'+to)+' 小节';
    const header='1 = '+W.pitchName(opt.root)+'　'+(notes[0].meter||opt.meter)+'　'+opt.bpm+' BPM　'+num(notes.at(-1))+' 小节';
    const modes={all:'三行对照',number:'简谱与孔位',staff:'五线谱与孔位',tab:'仅看孔位'};
    const action=(id,svg,txt,sub)=>'<button id="'+id+'">'+icon(svg)+'<span>'+txt+'<small>'+sub+'</small></span></button>';
    const initial='按「'+modes[opt.mode]+'」排版。原始 PNG 可以重新导入听风，恢复整首曲谱。';
    W.app.openPanel('导出「'+song.name+'」',
      '<div class="export-meta">'+esc(header)+'</div>'+
      (hasAB?'<label class="check clip-choice"><input type="checkbox" id="clipImage">图片只保存 A–B 选段（'+esc(label)+'）</label>':'')+
      '<button class="primary full" id="saveImage">'+icon('picture')+'下载曲谱图片 · PNG</button>'+
      '<small id="imageStatus" role="status">'+initial+'</small>'+
      '<div id="imagePages" class="presets" hidden></div>'+
      '<button id="imageZip" class="full" hidden>'+icon('folder')+'打包下载所有图片 · ZIP</button>'+
      '<div class="export-grid">'+
        action('printScore','print','打印 / PDF','打印时选择另存为 PDF')+
        action('downloadXML','music','MusicXML','带孔位和按键，可编辑')+
        action('downloadTab','file','孔位与简谱 · TXT','逐小节对照，可再导入')+
        action('downloadABC','edit','简谱 · TXT','保留调号、速度与拍号')+
        action('downloadMidi','note','旋律 · MIDI','按演奏顺序展开反复')+
        action('exportAll','folder','曲库备份 · JSON','含收藏和练习记录')+
      '</div><div id="notationError" class="warn" role="alert"></div>'+
      '<h3>音频'+(hasAB?' · A–B 选段':'')+'</h3>'+
      '<div class="export-grid audio-downloads">'+
        action('saveAudio','volume','当前混音 · WAV','按播放器音量')+
        action('saveBacking','music','纯伴奏 · WAV','适合自己跟吹')+
      '</div><small id="audioExportStatus" role="status">'+
      (hasAB?'只导出选段，直接从 A 点开始。':'全曲合奏含前奏。')+'音频不含节拍器。'+
      (!hasAB&&(!opt.backing||!opt.lead)?(opt.lead?'当前混音只含口琴。':opt.backing?'当前混音只含伴奏。':'当前混音静音。'):'')+
      '</small>'+(song.user?'<button class="link danger" id="remove">'+icon('trash')+'删除这首自建曲谱</button>':''),'export-panel');
    const panel=$('panel'),imageBtn=$('saveImage'),info=$('imageStatus'),pages=$('imagePages'),zip=$('imageZip');
    const choice=$('clipImage'),valid=()=>imageBtn.isConnected&&panel.open;
    const write=(suffix,data,type='text/plain;charset=utf-8')=>W.files.download(song.name+suffix,data,type);
    const audioStatus=$('audioExportStatus'),err=$('notationError');
    const scoreOpts={...opt,a:null,b:null};
    const busy=on=>{
      imageBtn.disabled=zip.disabled=on;
      if(choice)choice.disabled=on;
      for(const b of pages.children)b.disabled=on;
    };
    if(choice)choice.onchange=()=>{
      pages.hidden=zip.hidden=true;pages.replaceChildren();imageBtn.hidden=false;
      info.textContent=choice.checked?'仅保留选中的音符，重新导入后可单独练习这段。':initial;
    };
    imageBtn.onclick=async()=>{
      busy(true);info.textContent='正在排版…';
      try{
        await new Promise(resolve=>requestAnimationFrame(resolve));
        if(!valid())return;
        const cut=choice?.checked;
        const selected=cut?slice(song,notes,opt,label):{song,notes,options:scoreOpts};
        const book=await W.picture.prepare(selected.song,selected.notes,selected.options);
        const name=selected.song.name+'-12孔口琴谱';
        const download=async(i,button)=>{
          busy(true);
          try{
            const image=await book.page(i);
            if(!valid())return;
            const suffix=book.count>1?'-第'+(i+1)+'页':'';
            W.files.download(name+suffix+'.png',image,'image/png');
            info.textContent=book.count===1?'已生成高清 PNG。保留原图，重新导入时可还原'+(cut?'选段。':'整首曲谱。'):
              '已生成第 '+(i+1)+' 页，共 '+book.count+' 页。任意一张原图都能还原'+(cut?'选段。':'整首曲谱。');
            if(book.count>1)button.textContent='✓ 第 '+(i+1)+' 页';
          }catch(e){info.textContent=e.message||'生成图片失败，请重试。';}
          finally{busy(false);}
        };
        if(book.count===1)await download(0,imageBtn);
        else{
          pages.replaceChildren();pages.hidden=zip.hidden=false;
          for(let i=0;i<book.count;i++){
            const b=document.createElement('button');b.textContent='第 '+(i+1)+' 页';
            b.onclick=()=>download(i,b);pages.append(b);
          }
          imageBtn.hidden=true;
          zip.onclick=async()=>{
            busy(true);
            try{
              const blob=await W.picture.bundle(book,name,(n,count)=>{
                info.textContent='正在打包第 '+n+' / '+count+' 页…';return valid();
              });
              if(!valid()||!blob)return;
              W.files.download(name+'.zip',blob,'application/zip');
              info.textContent='已打包 '+book.count+' 页。解压后打开 PNG 即可看谱。';
            }catch(e){info.textContent=e.message||'打包失败，可以逐页下载。';}
            finally{busy(false);}
          };
          await download(0,pages.firstChild);
        }
      }catch(e){info.textContent=e.message||'图片排版失败，请重试。';}
      finally{busy(false);}
    };
    $('printScore').onclick=()=>{panel.close();window.print();};
    function notation(id,fn){
      $(id).onclick=()=>{err.textContent='';try{fn();}catch(e){err.textContent=e.message;err.scrollIntoView({block:'nearest'});}};
    }
    for(const [id,tabs]of [['downloadTab',true],['downloadABC',false]])notation(id,()=>{
      write(tabs?'-孔位.txt':'-简谱.txt',W.textScore.write(song,notes,scoreOpts,tabs));
    });
    notation('downloadXML',()=>write('.musicxml',W.notationExport.musicXML(song,notes,scoreOpts),'application/vnd.recordare.musicxml+xml'));
    notation('downloadMidi',()=>{
      const {sequence,clock}=W.sound.timeline(notes,scoreOpts);
      if(sequence.some(s=>s.n.m!=null&&(s.n.m<0||s.n.m>127)))throw Error('有音超出 MIDI 范围，请先调整八度。');
      const melody=sequence.map(s=>({...s.n,velocity:s.emphasis?.raw??Math.round(82*10**(((s.emphasis?.db||0)+(s.phrase?.db||0))/20))}));
      write('.mid',W.files.midiFile(melody,opt.bpm,opt.meter,clock.points,W.timing.base(song)),'audio/midi');
    });
    const buttons=[$('saveAudio'),$('saveBacking')];
    let audioJob=null;
    const cancelAudio=(msg='')=>{
      if(!audioJob)return;
      const job=audioJob;audioJob=null;job.abort();
      for(const el of buttons)el.disabled=false;
      audioStatus.textContent=msg;
    };
    const closeExport=()=>{
      if(valid())return;
      panel.removeEventListener('close',closeExport);
      cancelAudio();
    };
    panel.addEventListener('close',closeExport);
    for(const id of ['saveAudio','saveBacking'])$(id).onclick=async()=>{
      if(audioJob)return;
      const justMusic=id==='saveBacking',params={...opt};
      if(justMusic)Object.assign(params,{lead:0,backing:63,volume:90});
      if(!(params.lead||params.backing)||!params.volume){audioStatus.textContent='当前混音静音。请在「伴奏」里调高音量。';return;}
      if(!params.lead&&!player.part.length){audioStatus.textContent='当前段没有可导出的伴奏。';return;}
      const job=audioJob=new AbortController();
      buttons.forEach(el=>el.disabled=true);
      const text=document.createElement('span');
      text.textContent='正在本机合成音频…';
      const cancelBtn=document.createElement('button');
      cancelBtn.type='button';cancelBtn.id='cancelAudio';cancelBtn.className='link';
      cancelBtn.textContent='取消导出';
      cancelBtn.onclick=()=>{if(audioJob===job)cancelAudio('已取消音频导出。');};
      audioStatus.replaceChildren(text,cancelBtn);
      let last=-1;
      try{
        const buf=await W.bounce.render(player.plan,player.part,{
          ...params,
          signal:job.signal,
          onProgress:ratio=>{
            if(audioJob!==job||job.signal.aborted||!valid())return;
            const percentage=Math.floor(Math.max(0,Math.min(1,ratio))*20)*5;
            if(percentage!==last)text.textContent='正在合成音频 '+percentage+'%';
            last=percentage;
          }
        });
        if(audioJob!==job||job.signal.aborted||!valid())return;
        write((justMusic?'-伴奏':'-示范')+(hasAB?'-AB':'')+'.wav',W.bounce.wave(buf),'audio/wav');
        audioStatus.textContent='音频已生成。';
      }catch(e){
        if(audioJob===job&&!job.signal.aborted&&valid()){
          audioStatus.textContent=e?.name==='AbortError'?'已取消音频导出。':e?.message||'音频导出失败，请缩短选段重试。';
        }
      }finally{
        if(audioJob===job){
          audioJob=null;
          buttons.forEach(el=>el.disabled=false);
        }
      }
    };
    $('exportAll').onclick=backup;
    if($('remove'))$('remove').onclick=remove;
  }
  W.exportPanel={open};
})();
