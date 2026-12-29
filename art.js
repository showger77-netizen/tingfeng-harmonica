/* Tiny inline icon set and scalable song jackets. */
(() => {
  'use strict';
  const W=window.Wind;
  const paths={
    plus:'M12 5v14M5 12h14',minus:'M5 12h14',x:'M6 6l12 12M18 6L6 18',
    search:'M20.5 20.5l-5-5M18 10.5A7.5 7.5 0 1 1 3 10.5a7.5 7.5 0 1 1 15 0',
    heart:'M20.5 5.7c-2.1-2.4-6.3-2.3-8.5.6-2.2-2.9-6.4-3-8.5-.6-2.2 2.6-1.9 6.2 1 9L12 21l7.5-6.3c2.9-2.8 3.2-6.4 1-9z',
    folder:'M3 6a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v11H3ZM3 10h18',
    harp:'M2 6h20v12H2zM2 10h20M2 15h20M6 10v5M10 10v5M14 10v5M18 10v5',
    settings:'M10 2h4l.7 2.5 2 .9 2.3-1.2 2.4 3-1.6 2 .6 2.1 2 1-.9 3.8-2.7.2-1.5 1.7.3 2.4-3.5 1.5-1.8-2h-1.9l-1.8 2-3.5-1.5.4-2.5L4 16.2l-2.6-.4-.6-3.7 2.6-1 .5-2.2-1.4-1.7 2.4-3L7.2 5.4l2-.9zM15.7 12a3.7 3.7 0 1 1-7.4 0 3.7 3.7 0 0 1 7.4 0',
    globe:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2q-9 10 0 20 9-10 0-20',
    right:'m9 6 6 6-6 6',down:'m6 9 6 6 6-6',library:'M4 4v16M8 4v16M12 7v13M16 4l4 16',
    edit:'M15.5 4.5l4 4M4 16 16.5 3.5a2.83 2.83 0 0 1 4 4L8 20l-5 1zM13 21h8',
    download:'M12 3v12M7 10l5 5 5-5M3 15v5h18v-5',
    layers:'M2 8l10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5',
    tune:'M3 8h16l-4-4m6 12H5l4 4',repeat:'M18 2l3 4-3 4M3 11V9a3 3 0 0 1 3-3h15M6 22l-3-4 3-4M21 13v2a3 3 0 0 1-3 3H3',
    sliders:'M3 6h8m4 0h6M3 12h2m4 0h12M3 18h11m4 0h3M15 6a2 2 0 1 1-4 0 2 2 0 0 1 4 0M9 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0M18 18a2 2 0 1 1-4 0 2 2 0 0 1 4 0',
    expand:'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5',collapse:'M4 9h5V4m6 0v5h5m0 6h-5v5m-6 0v-5H4',
    help:'M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0M9.6 9a2.5 2.5 0 1 1 4 2q-1.6.9-1.6 2.4m0 3.2v.1',
    prev:'M5 5h1v14H5zM19 5 8.5 12 19 19Z',next:'M19 5h-1v14h1zM5 5l10.5 7L5 19Z',play:'M6 4v16l13-8Z',
    pause:'M6 5h4v14H6zM14 5h4v14h-4z',restart:'M4 4v6h6M4 10a8.5 8.5 0 1 1 .5 6',
    note:'M10 18V4l9-2v13M10 9l9-2M10 18q0 3-4 3t-3-3q2-3 7-2M19 15q0 3-4 3t-3-3q2-3 7-2',
    metro:'M9 3h6l5 18H4L9 3ZM5 17h14m-7 0 7-13m-4 3 3 2',
    mic:'M9 5a3 3 0 1 1 6 0v7a3 3 0 1 1-6 0zM5 10v2a7 7 0 1 0 14 0v-2M12 19v3m-4 0h8',
    volume:'M3 9h4l5-5v16l-5-5H3zM16 8q4 4 0 8M19 5q7 7 0 14',
    lock:'M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3M12 14v3',
    picture:'M3 3h18v18H3zM3 16l5-5 4 4 3-3 6 6M16 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0',
    wave:'M2 10v4M6 6v12M10 2v20M14 8v8M18 4v16M22 9v6',
    file:'M5 2h9l5 5v15H5zM14 2v5h5M9 12h6M9 16h4',
    rotate:'M20 4v6h-6M20 10a8.5 8.5 0 1 0-.5 6',check:'M4 12l5 5L20 6',
    print:'M6 8V3h12v5M6 17H3V8h18v9h-3M6 14h12v7H6zM17 11h1',
    trash:'M4 6h16M6 6l1 15h10l1-15M9 6V3h6v3M10 10v7m4-7v7',
    info:'M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0M12 16v-5m0-4v.1',
    save:'M4 3h13l4 4v14H3V3zM8 3v6h8V3M8 21v-7h8v7',
    start:'M5 3v18M5 4h14l-4 5 4 5H5',music:'M3 5h11M3 10h8M3 15h6M16 17V6l5 2M16 17c0 4-7 5-7 1s7-5 7-1'
  };
  function icon(name,fill=false) {
    return '<svg viewBox="0 0 24 24" class="ico" fill="'+(fill||['play','prev','next','pause'].includes(name)?'currentColor':'none')+'" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+(paths[name]||paths.music)+'"/></svg>';
  }
  function icons(parent=document) {
    parent.querySelectorAll('i[data-icon]').forEach(n=>{n.outerHTML=icon(n.dataset.icon);});
  }
  const palette={
    sky:['#a3d4d7','#fff4d8','#ffd68b','#7aa6a2','#3d7773','#174f49'],
    moon:['#4c7093','#fbc8ac','#fcf3db','#767c9b','#435575','#222f50'],
    road:['#fab695','#ffeaca','#fff5cd','#cf8567','#965962','#5b3d50'],
    lake:['#9cbdd8','#f8e5cf','#fff5cd','#8397b3','#41667a','#203e57'],
    flower:['#f2c5c4','#fff1dc','#fff4bf','#be8898','#996375','#633d5a'],
    sun:['#efb553','#fff1b0','#fffbe5','#d19360','#975236','#743f3a'],
    scale:['#b0c7a2','#fff6cf','#f9cf72','#719378','#44715b','#224e45']
  };
  let id=0;
  function artwork(art='sky',wide=false) {
    const uid='art'+id++,p=palette[art]||palette.sky;
    const [sky,dawn,sun,far,near,ink]=p;
    const clouds=(x,y,k)=>'<path transform="translate('+x+' '+y+')scale('+k+')" d="M0 0 Q3-4 18-4 Q23-13 34-10 Q42-30 61-23 Q74-21 79-8 Q94-12 100-5 Q119-5 127 0Z" fill="#fffdf2" opacity=".72"/>';
    const bird=(x,y,k)=>'<path stroke="'+ink+'" stroke-linecap="round" stroke-width="1.3" fill="none" d="M'+x+' '+y+'q'+5*k+' 0 '+7*k+' '+4*k+'q'+4*k+' '+(-6*k)+' '+9*k+' '+(-6*k)+'"/>';
    const trees=(x,y,count,k,color)=>{
      let a='';
      for(let i=0;i<count;i++){
        let t=k*(.6+Math.sin(i*13)*.18+Math.cos(i*31)*.17);
        a+='<path transform="translate('+(x+i*k*8)+' '+(y+Math.sin(i*.72)*3)+')scale('+t+')" fill="'+color+'" d="M-4 6V0h-6l5-8h-3l6-8h-3l6-12 6 12H5l5 8H7l6 8H4v6Z"/>';
      }
      return a;
    };
    let scene='<rect x="-100" y="-20" width="620" height="220" fill="url(#'+uid+')"/><circle cx="'+(wide?190:270)+'" cy="58" r="'+(wide?32:36)+'" fill="'+sun+'"/>';
    if(art==='moon')for(let i=0;i<36;i++)scene+='<circle cx="'+(i*111%460)+'" cy="'+(i*13%74)+'" r="'+(i%3===0?1.1:.6)+'" fill="#fff4d4"/>';
    scene+=clouds(44,77,.77)+clouds(330,59,.95)+clouds(172,88,.45);
    scene+='<path d="M-8 117L55 92 86 102 116 81 152 106 188 88 212 102 238 82 269 101 303 78 336 99 375 82 401 93 464 67V170H-8Z" fill="'+far+'" opacity=".52"/>';
    if(art==='sky'){
      // Small floating grove with a weather station and windmill.
      scene+=`<g transform="translate(${wide?257:289} 70)scale(${wide?.9:1.26})">
        <path d="M-50 4L-36 16 -23 18 -15 30 -6 25 1 35 8 30 16 32 27 15 41 11 48 1Z" fill="#557c6c"/>
        <path d="M-19 9L-6 25 1 35 8 30 16 32 27 15 41 11 48 1Z" fill="#315e56"/>
        <path d="M-44 5L-21 11 -24 16 -36 14ZM2 10L19 8 9 19 4 29ZM23 10L32 9 25 16Z" fill="#83a47e"/>
        <path d="M-26 5L-26 19M-11 4L-11 31M18 4L18 24" stroke="#b9e4dc" stroke-width="1.4" opacity=".85"/>
        <ellipse cx="0" cy="1" rx="49" ry="7" fill="#82a551"/>
        ${trees(-30,0,9,.82,'#387268')}
        <path d="M-22 1v-15L-14-22 -6 -13V1ZM-2 1v-28H10V2Z" fill="#fff0c2"/>
        <path fill="#b75e3f" d="M-25-12l11-11 11 11ZM-5-25L4-39 13-25Z"/>
        <path d="M1 1v-8h5v8M2-18h4v-5H2ZM-16-9h4v4h-4Z" fill="#4c6f6b"/>
        <path d="M5-37v-10l11 3-10 3" stroke="#995a42" fill="#e9954f"/>
        ${trees(-46,4,5,.68,'#265c47')}${trees(13,4,6,.63,'#215247')}
        <path d="M-38 5Q-24 0 -12 4T14 3T42 5" fill="none" stroke="#b8c55f" stroke-width="3"/>
        <path d="M-42 21l6 2-2 4-5-3m63 12 5-2 1 4-6 3" fill="#4c786e"/>
      </g>`;
    }
    scene+=clouds(120,117,.95)+clouds(328,114,.71)+bird(135,54,.83)+bird(148,41,.58)+bird(329,70,.7);
    scene+='<path fill="'+near+'" d="M0 123L68 119 145 135 197 112 227 125 265 116 300 127 371 103 430 112 463 89V175H0Z"/>';
    scene+='<path fill="'+dawn+'" opacity=".78" d="M0 135H455V166H0Z"/>';
    scene+='<path fill="'+ink+'" d="M0 110Q140 114 218 155H357L431 110 460 104V169H0Z"/>';
    scene+=trees(375,132,14,.92,ink)+trees(145,142,9,.82,ink);
    if(art==='road'||art==='sun')scene+='<path d="M283 135 Q218 144 270 152L307 164H249L224 151Q214 140 283 135" fill="'+sun+'"/>';
    if(art==='flower')for(let i=0;i<22;i++)scene+='<circle cx="'+(225+i*35%148)+'" cy="'+(75+i*27%70)+'" r="'+(i%3+2)+'" fill="#ffe0da"/>';
    if(art==='scale')scene+='<g transform="translate(287 80)rotate(-18)"><rect x="-47" y="-18" width="94" height="36" rx="8" fill="'+ink+'"/><path stroke="#fff4d1" stroke-width="13" stroke-dasharray="6 4" d="M-42 4h84"/></g>';
    return '<svg preserveAspectRatio="xMidYMid slice" viewBox="'+(wide?'0 0 450 155':'200 0 155 155')+'" focusable="false" aria-hidden="true"><defs><linearGradient id="'+uid+'" x1="0" y1="0" x2="0" y2="1"><stop stop-color="'+sky+'"/><stop offset=".85" stop-color="'+dawn+'"/></linearGradient></defs>'+scene+'</svg>';
  }
  Object.assign(W,{icon,icons,artwork});
})();
