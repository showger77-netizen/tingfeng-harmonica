/* Included by package.py only. All inputs were embedded by the local build.
   Decompress data, never external scripts or user-provided code. */
(() => {
  'use strict';
  const W=window.Wind;
  function inflate(id){
    const node=document.getElementById(id);
    const text=node.textContent;
    const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(text):decode64(text);
    const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    return new Response(stream);
  }
  function decode64(text){
    const raw=atob(text),out=new Uint8Array(raw.length);
    for(let i=0;i<out.length;i++)out[i]=raw.charCodeAt(i);
    return out;
  }
  // Undo byte separation, zigzag and the 3rd difference in the 16-bit
  // integer domain. Each audio sample has its own prediction history.
  async function restoreBank(name,bank){
    const u=new Uint8Array(await inflate('wind-'+name).arrayBuffer());
    let off=0;
    for(const sample of Object.values(bank)){
      const n=sample[5],raw=new Uint8Array(2*n);
      let a=0,b=0,c=0;
      for(let i=0;i<n;i++){
        const z=u[off+i]|(u[off+n+i]<<8);
        a=(a+((z>>>1)^-(z&1)))&65535;
        b=(b+a)&65535;
        c=(c+b)&65535;
        raw[2*i]=c;raw[2*i+1]=c>>>8;
      }
      sample[5]=raw;
      off+=2*n;
    }
    if(off!==u.length)throw Error('Incomplete sample bank '+name);
    document.getElementById('wind-'+name).remove();
  }
  let kit;
  W.getPitchKit=async()=>{
    if(window.pitchKit)return window.pitchKit;
    if(document.readyState==='loading')await new Promise(resolve=>document.addEventListener('DOMContentLoaded',resolve,{once:true}));
    try{
      kit??=inflate('wind-kit').json();
      window.pitchKit=await kit;
      document.getElementById('wind-kit')?.remove();
      return window.pitchKit;
    }catch{
      kit=null;throw Error('无法读取内置识别模型，请重新打开完整的单文件版。');
    }
  };
  // Start each block as soon as the HTML parser reaches it, overlapping
  // decompression with reading the rest of the file.
  const pending=[];
  let problem;
  W.pcmBanks={};
  W.unpackBlock=(name,bank)=>{
    pending.push((async()=>{
      if(bank){
        W.pcmBanks[name]=bank;
        await restoreBank(name,bank);
      }else{
        Object.assign(W,await inflate('wind-'+name).json());
        document.getElementById('wind-'+name).remove();
      }
    })().catch(error=>{problem??=error;}));
  };
  W.unpack=async(init)=>{
    try{
      await Promise.all(pending);
      if(problem)throw problem;
      delete W.unpackBlock;delete W.unpack;
      init();
    }catch(error){
      const message=typeof DecompressionStream==='undefined'?'请用较新的 Chrome 或 Edge 浏览器打开此文件。':'离线数据读取失败，请确认文件完整后重新打开。';
      document.getElementById('songs').textContent=message;
      document.getElementById('title').textContent=message;
      throw error;
    }
  };
})();
