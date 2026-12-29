/* Local, deterministic recognition for printed numbered notation and treble-clef lines. */
(() => {
  'use strict';
  const W=window.Wind, {clamp,pc}=W;
  const med = a=>a.length ? a.slice().sort((x,y)=>x-y)[Math.floor(a.length/2)] : 0;
  const sum = a=>a.reduce((s,n)=>s+n,0);
  const average = a=>a.length?sum(a)/a.length:0;
  const best = (a,score)=> a.reduce((s,v)=>!s||score(v)>score(s)?v:s,null);
  const nearest = (a,x,fn)=> best(a,v=>-Math.abs(fn(v)-x));
  function grey(pixels,cut) {
    const {width:w,height:h,data}=pixels;
    const a=new Uint8Array(w*h), counts=new Uint32Array(256);
    for(let i=0;i<a.length;i++) {
      let k=i*4;
      a[i]=255-((255-(data[k]*.3+data[k+1]*.59+data[k+2]*.11))*data[k+3]/255);
      counts[a[i]]++;
    }
    let black=0,left=0,threshold=156, quality=0;
    const total=counts.reduce((t,n,i)=>t+n*i,0);
    for(let k=0;k<255;k++) {
      black+=counts[k];left+=counts[k]*k;
      if(!black||black===a.length) continue;
      let q=(a.length*left-total*black)**2/(black*(a.length-black));
      if(q>quality) {threshold=k;quality=q;}
    }
    threshold=cut||clamp(threshold+4,118,180);
    const rows=new Uint32Array(h);
    for(let y=0;y<h;y++) for(let x=0;x<w;x++){
      const i=y*w+x;
      rows[y]+=a[i]=+(a[i]<=threshold);
    }
    return {a,w,h,rows,threshold};
  }
  function runs(a,fn){
    let out=[];
    for(let i=0;i<a.length;i++) if(fn(a[i],i)){
      let j=i;
      while(j+1<a.length&&fn(a[j+1],j+1))j++;
      out.push({l:i,r:j,c:(i+j)/2,len:j+1-i});
      i=j;
    }
    return out;
  }
  function components(m) {
    const {a,w,h}=m, seen=a.slice(),queue=new Int32Array(a.length);
    const parts=[];
    for(let i=0;i<seen.length;i++){
      if(!seen[i])continue;
      let x=i%w,y=(i/w)|0,l=x,r=x,t=y,b=y,n=1;
      seen[i]=0;queue[0]=i;
      for(let k=0;k<n;k++){
        const j=queue[k],u=j%w,v=(j/w)|0;
        if(u<l)l=u;if(u>r)r=u;if(v<t)t=v;if(v>b)b=v;
        for(let iy=Math.max(v-1,0);iy<=Math.min(v+1,h-1);iy++){
          for(let ix=Math.max(u-1,0);ix<=Math.min(u+1,w-1);ix++){
            const z=iy*w+ix;
            if(seen[z]){seen[z]=0;queue[n++]=z;}
          }
        }
      }
      if(n>1)parts.push({l,r,t,b,x:(l+r)/2,y:(t+b)/2,w:r-l+1,h:b-t+1,n});
      if(parts.length>80000) throw Error('图片噪点太多，请先截取清晰的谱面。');
    }
    return parts;
  }
  function lines(m) {
    const {a,w,h,rows}=m;
    const out=[];
    const bands=runs(rows,n=>n>Math.max(w*.15,24)).map(b=>{
      let peak=0;
      for(let y=b.l;y<=b.r;y++)peak=Math.max(peak,rows[y]);
      while(rows[b.l]<peak*.68)b.l++;
      while(rows[b.r]<peak*.68)b.r--;
      return {l:b.l,r:b.r,c:(b.l+b.r)*.5,len:b.r-b.l+1,peak};
    });
    for(let i=0;i+4<bands.length;i++){
      const group=bands.slice(i,i+5);
      const gap=(group[4].c-group[0].c)/4;
      if(group.some(f=>f.peak<.58*Math.max(...group.map(h=>h.peak))) || gap<3 || gap>Math.max(48,w/12) || group.some((v,j)=>v.len>gap*.55||Math.abs(v.c-group[0].c-gap*j)>gap*.17+.35)) continue;
      const xx=new Uint8Array(w);
      for(let x=0;x<w;x++)for(const b of group){
        for(let y=b.l;y<=b.r;y++) if(a[y*w+x]) {xx[x]++;break;}
      }
      let edges=runs(xx,n=>n>=3).filter(b=>b.len>gap*2);
      if(!edges.length)continue;
      let l=edges[0].l,r=edges.at(-1).r;
      if(r-l<gap*9)continue;
      out.push({t:group[0].c,b:group[4].c,g:gap,l,r,group});
      i+=4;
    }
    return out;
  }
  const BW=12,BH=18;
  function glyph(m,b) {
    const {a,w}=m;
    const d=new Float32Array(BW*BH);
    for(let i=0;i<b.h;i++)for(let j=0;j<b.w;j++){
      if(!a[(b.t+i)*w+b.l+j])continue;
      const xx=(j+.5)*BW/b.w-.5,yy=(i+.5)*BH/b.h-.5;
      const x=Math.floor(xx),y=Math.floor(yy);
      for(let v=y;v<=y+1;v++)for(let u=x;u<=x+1;u++){
        if(u>=0&&u<BW&&v>=0&&v<BH)d[v*BW+u]+=(1-Math.abs(v-yy))*(1-Math.abs(u-xx));
      }
    }
    let norm=0;
    for(let i=0;i<d.length;i++){d[i]=Math.min(1,d[i]*BW*BH/(b.w*b.h));norm+=d[i]*d[i];}
    norm=Math.sqrt(norm)||1;
    for(let i=0;i<d.length;i++)d[i]/=norm;
    return d;
  }
  let patterns;
  function train() {
    if(patterns)return patterns;
    patterns=[];
    const c=document.createElement('canvas');c.width=64;c.height=64;
    const ctx=c.getContext('2d',{willReadFrequently:true});
    for(const [font,weight,size] of [
      ['Arial',400,22],['Arial',400,32],['Arial',700,32],['Segoe UI',400,25],
      ['Calibri',400,29],['Microsoft YaHei',400,26],['SimHei',400,30],['Times New Roman',400,28],
      ['sans-serif',500,19],['SimSun',400,28],['system-ui',600,26]
    ]){
      for(const ch of '0123456789#bCDEFGAB♯♭'){
        ctx.clearRect(0,0,64,64);
        ctx.font=weight+' '+size+'px "'+font+'",sans-serif';ctx.fillText(ch,8,46);
        const img=grey(ctx.getImageData(0,0,64,64),170);
        const b=best(components(img),p=>p.n);
        if(b)patterns.push({ch:ch==='♯'?'#':ch==='♭'?'b':ch,d:glyph(img,b),ratio:b.w/b.h});
      }
    }
    return patterns;
  }
  function bounds(parts){
    const t=Math.min(...parts.map(p=>p.t)),b=Math.max(...parts.map(p=>p.b));
    const l=Math.min(...parts.map(p=>p.l)),r=Math.max(...parts.map(p=>p.r));
    return {t,b,l,r,w:r+1-l,h:b+1-t,x:(l+r)/2,y:(t+b)/2};
  }
  function readGlyph(m,b,chars) {
    const d=glyph(m,b), ratio=b.w/b.h;
    let res={c:'',q:-2};
    for(const p of train()) {
      if(!chars.includes(p.ch)) continue;
      let q=0;
      for(let i=0;i<d.length;i++)q+=d[i]*p.d[i];
      q-=Math.min(.25,Math.abs(Math.log(p.ratio/ratio))*.14);
      if(q>res.q)res={c:p.ch,q};
    }
    return res;
  }
  function findRows(m,parts,staves,groups=[]) {
    const {w,h}=m, out=[];
    let cand=parts.filter(b=>b.h>=Math.max(w/190,8) && b.h<Math.max(w*.10,96) && b.w/b.h>.15 && b.w/b.h<1.02 && b.n/(b.w*b.h)<.84);
    if(cand.length>10000) throw Error('请只截取要识别的谱行。');
    cand=cand.map(b=>({...b,...readGlyph(m,b,'01234567')})).filter(b=>b.q>.61);
    cand.sort((a,b)=>a.y-b.y);
    for(const b of cand){
      let row=out.findLast(r=>Math.abs(r.y-b.y)<r.h*.26 && Math.abs(r.h-b.h)<r.h*.28);
      if(!row){row={y:b.y,h:b.h,notes:[]};out.push(row);}
      row.notes.push(b);
    }
    let good=out.filter(row=>{
      row.h=med(row.notes.map(b=>b.h));row.y=med(row.notes.map(b=>b.y));
      row.notes.sort((a,b)=>a.x-b.x);
      row.q=average(row.notes.map(b=>b.q));
      if(row.q>.72)groups.push(row);
      return row.q>.685 && row.notes.length>=2 && row.notes.at(-1).x-row.notes[0].x>row.h*1.3;
    });
    if(staves.length) {
      const mixed=[];
      for(let j=0;j<staves.length;j++){
        const staff=staves[j], yMax=staves[j+1]?.t||h;
        const choices=good.filter(r=>r.y>staff.b+staff.g*2.6 && r.y<yMax-staff.g && r.y-staff.b<staff.g*18 && r.h>staff.g*1.05 && r.h<staff.g*4.8);
        const row=choices.find(r=>r.notes.length>=3) || choices[0];
        if(row) mixed.push({...row,staff});
      }
      if(mixed.length)return mixed;
    }
    if(!good.length)return [];
    let hh=med(good.flatMap(row=>row.notes.map(b=>b.h)));
    return good.filter(r=>r.h>hh*.72 && r.h<hh*1.32 && (r.notes.length>=3||r.q>.76));
  }
  // Some printed charts put harmonica hole numbers below the numbered melody.
  // Each bar separator spans both lines. Look for those long, often pale rules
  // independently of the black digit threshold, then verify the two rows align.
  function pairedRows(m,pixels,groups,parts,staves){
    const {width:w,height:h,data}=pixels;
    const dark=(x,y)=>{
      const k=4*(y*w+x);
      return data[k+3]>120&&data[k]+2*data[k+1]+data[k+2]<956;
    };
    const rows=[];
    for(const r of groups){
      if(r.q<.73||r.y+r.h*3.65>=h||r.h<8)continue;
      const Y=Math.round(r.y),sz=r.h;
      const cols=new Uint8Array(w);
      for(let x=0;x<w;x++){
        const probe=Y+Math.round(sz*1.8);
        if(!dark(x,probe)&&!dark(x,probe+2))continue;
        for(let i=0;i<14;i++)if(dark(x,Y+Math.round(sz*(i*.34-.54))))cols[x]++;
      }
      const rules=[];
      for(const band of runs(cols,n=>n>=12)){
        if(band.len>sz*.29)continue;
        let t=Y,b=Y;
        const ink=y=>{for(let x=band.l;x<=band.r;x++)if(dark(x,y))return true;return false;};
        for(let y=Y;y>Math.max(1,Y-1.45*sz);y--){
          if(ink(y))t=y;
          else if(t-y>Math.max(2,sz*.12))break;
        }
        for(let y=Y+1;y<Math.min(h,Y+5.35*sz);y++){
          if(ink(y))b=y;
          else if(y-b>Math.max(2,sz*.12))break;
        }
        // Ties intersect the upper endpoint of many rules. Measure down
        // from the digit baseline to avoid counting part of a tie as a rule.
        const unit=(b-Y+.5)/59;
        if(unit*14>sz*1.19||unit*14<sz*.84||Y-t<7*unit||Y-t>22*unit)continue;
        rules.push({x:band.c,unit});
      }
      if(!rules.length)continue;
      const u=med(rules.map(a=>a.unit)),end=rules.at(-1).x;
      const staff=staves.find(s=>Y>s.b+2.7*s.g&&Y<s.b+9*s.g);
      if(staff&&Math.abs(staff.g/u-8.9)>1.2)continue;
      const digits=[];
      // A compressed 1 can be very narrow. Recover only at a hole-aligned
      // position; ignore sharp/flat signs beside digits on the same baseline.
      const lower=parts.filter(b=>Math.abs(b.y-r.y-47*u)<u*2.15&&
        (b.h>u*9&&b.h<u*16&&b.w<13*u||b.h>u*24&&b.h<u*31&&Math.abs(b.w-b.h)<u*3||b.h<u*3&&b.w>u*6));
      const aligned=b=>lower.some(a=>Math.abs(a.x-b.x)<u*6.6);
      const band=parts.filter(b=>Math.abs(b.y-r.y)<u*1.8&&b.h>u*10.8&&b.h<u*17&&b.w>u*2&&b.w<u*12);
      for(const b of band.sort((a,b)=>a.x-b.x)){
        const choice=readGlyph(m,b,'01234567');
        if(choice.q<.6&&!(choice.c==='1'&&choice.q>.41&&aligned(b)))continue;
        if(digits.length&&b.x-digits.at(-1).x<16*u)digits.pop();
        digits.push({...b,...choice});
      }
      // Thin en dashes for silent beats may disappear in a recompressed JPEG.
      const matched=digits.filter(d=>aligned(d)||d.c==='0'&&d.q>.75&&lower.length);
      if(!digits.length||matched.length<.62*digits.length||end<digits[0].x)continue;
      if(rows.some(row=>Math.abs(row.y-r.y)<sz*.65))continue;
      rows.push({...r,notes:digits,staff,paired:{u,divs:rules.map(r=>r.x)}});
    }
    return rows.sort((a,b)=>a.y-b.y);
  }
  function rowTokens(m,parts,row){
    const {a,w,h}=m,sz=row.h, Y=row.y;
    const u=row.paired?.u;
    const near=parts.filter(b=>b.y>Y-1.7*sz&&b.y<Y+(u?2:1.6)*sz);
    const dots=near.filter(b=>b.h<=sz*.39&&b.w<=sz*.42&&b.n>=Math.max(2,sz*sz*.008)&&b.w/b.h<2.5);
    const divs=near.filter(b=>b.h>=sz*1.18&&b.y<Y+sz*.55&&b.t<Y-sz*.35&&b.b>Y+sz*.15&&b.w<=sz*.42);
    const flags=near.filter(b=>b.h>=sz*.46&&b.h<=sz*1.25&&b.w<=sz*.76&&b.y<Y+.05*sz);
    // Re-read the number band in case a dot or stem touched a glyph.
    if(!row.paired)for(const q of near) {
      if(q.h<sz*1.08||q.h>sz*1.83||q.w>sz*.88||q.w<sz*.26||Math.abs(q.t-Y+sz*.5)>sz*.14||row.notes.some(d=>Math.abs(d.x-q.x)<sz*.45))continue;
      const b={...q,b:Math.round(Y+(sz-1)/2),y:Y};
      b.h=b.b-b.t+1;
      const r=readGlyph(m,b,'01234567');
      if(r.q>.72)row.notes.push({...b,...r});
    }
    const dashes=near.filter(b=>Math.abs(b.y-Y)<sz*.2&&b.h<sz*.27&&b.w>sz*.42&&b.w<sz*2.4);
    const symbols=[...row.notes,...dashes.map(b=>({...b,c:'-',q:.9}))].sort((a,b)=>a.x-b.x);
    const divX=row.paired?.divs||divs.map(b=>b.x).sort((a,b)=>a-b);
    const dark=(x,y)=>a[Math.round(y)*w+Math.round(x)]||0;
    for(let j=0;j<symbols.length;j++){
      const b=symbols[j],next=symbols[j+1],prev=symbols[j-1];
      b.bar=divX.some(x=>x>b.r && (!next||x<next.l));
      if(b.c==='-'){b.token='-';continue;}
      let under=0, inLine=false;
      for(let y=b.b+1;y<=Math.min(h-1,b.b+(u?13*u:sz*.49));y++){
        let count=0;
        for(let x=Math.round(b.x-sz*.32);x<=b.x+sz*.32;x++)count+=dark(x,y);
        if(count>=sz*.48) {if(!inLine)under++;inLine=true;}else inLine=false;
      }
      const lowEdge=u?Y+(20+3*under)*u:b.b+sz*.65;
      const octaves=dots.filter(d=>Math.abs(d.x-b.x)<sz*.29 && (d.y>b.b&&d.y<lowEdge||d.y<b.t&&d.y>b.t-(u?14*u:sz*.57)));
      let low=octaves.filter(d=>d.y>Y).length;
      if(!low&&!u) {
        let amount=0;
        for(let y=b.b+1;y<=(u?Y+(15+3*under)*u:b.b+sz*.64);y++) {
          let black=0;
          for(let x=Math.round(b.x-.37*sz);x<=b.x+.37*sz;x++)black+=dark(x,y);
          if(black>0 && black<sz*.41 && dark(b.x,y) && (!under||y>b.b+sz*.25))amount+=black;
        }
        if(amount>=Math.max(3,sz*sz*.013))low=1;
      }
      const oct=b.c==='0'?0:octaves.filter(d=>d.y<Y).length-low;
      const dotted=dots.some(d=>d.x>b.r+sz*.045 && d.x<b.r+sz*.8 && Math.abs(d.y-Y)<sz*.19 && d.x<(next?.l||w)-sz*.05);
      let accidental='';
      if(b.c!=='0'){
        const fl=flags.find(f=>f.r<b.l && f.r>=b.l-sz*.62&&f.l>(prev?.r??0) && f.y<=Y-.12*sz&&f.y>=Y-.72*sz);
        if(fl){
          const v=readGlyph(m,fl,'#b');
          if(v.q>.44)accidental=v.c;
        }
        if(u&&!accidental){
          // JPEG quantization can break the two bars of a sharp into two parts.
          const fragments=near.filter(d=>Math.abs(d.x-b.x+11*u)<3*u&&d.r<b.l&&Math.abs(d.y-Y+2.5*u)<6*u);
          if(fragments.length){
            const t=Math.min(...fragments.map(d=>d.t)),end=Math.max(...fragments.map(d=>d.b));
            const l=Math.min(...fragments.map(d=>d.l)),r=Math.max(...fragments.map(d=>d.r));
            if(end-t>7*u&&r-l>=3*u&&r-l<10*u){
              const v=readGlyph(m,{l,t,w:r+1-l,h:end+1-t},'#b');
              if(v.q>.48)accidental=v.c;
            }
          }
        }
      }
      b.under=Math.min(under,u?4:3);
      b.oct=oct;b.dot=dotted;b.acc=accidental;
      b.token=accidental+b.c+(oct<0?',':"'").repeat(Math.abs(oct))+'/'.repeat(b.under)+(dotted?'.':'');
    }
    const arc = (x0,x1,oct=0) => {
      if(x1<=x0)return 0;
      let n=0;
      // On paired charts ties sit above the octave dots, below triplet marks.
      const lift=oct>0?6+4.2*(oct-1):0;
      const top=u?Y-(18+lift)*u:Y-1.65*sz,bottom=u?Y-(9+lift)*u:Y-sz*.61;
      for(let x=Math.ceil(x0);x<=x1;x++){
        for(let y=Math.floor(top);y<bottom;y++)if(dark(x,y)){n++;break;}
      }
      return n/(x1-x0);
    };
    let notes=symbols.filter(b=>b.c!=='-');
    for(let j=0;j<notes.length;j++){
      const p=notes[j], nxt=notes[j+1], first=notes[j-1];
      const triple=near.find(v=>Math.abs(v.x-p.x)<sz*.28 && v.h>sz*.32 && v.h<sz*.78 && v.b<p.t && v.b>p.t-.7*sz);
      if(!u && first && nxt && triple && !first.bar&&!p.bar && arc(first.x,nxt.x)>.6 && readGlyph(m,triple,'01234567').c==='3'){
        first.tie=p.tie=false;
        for(const f of [first,p,nxt]) f.token=f.token.replace(/\/*$/,t=>t?':1/3':':2/3');
        j++;
      }
      if(nxt && !p.token.includes('/3') && p.c!=='0' && p.c===nxt.c && p.oct===nxt.oct && p.acc===nxt.acc && arc(p.x,nxt.x,p.oct)>.62) p.tie=true;
    }
    if(notes.length) {
      notes[0].tieIn=arc(notes[0].x-1.25*sz,notes[0].x,notes[0].oct)>.7;
      notes.at(-1).tieOut=arc(notes.at(-1).x,notes.at(-1).x+1.25*sz,notes.at(-1).oct)>.7;
    }
    if(u){
      // Horizontal triplet brackets may be well above octave dots and ties.
      const marks=parts.filter(d=>d.y>Y-48*u&&d.y<Y-17*u);
      const rules=marks.filter(d=>d.h<2.8*u&&d.w>=8*u);
      // JPEG can split the small grey 3 into several disconnected fragments.
      // Reassemble the label only when centered between two bracket strokes.
      const labels=[];
      for(const left of rules){
        const right=rules.find(d=>Math.abs(d.l-left.r-14*u)<3*u&&Math.abs(d.w-left.w)<4*u&&Math.abs(d.y-left.y)<2*u);
        if(!right)continue;
        const ink=marks.filter(d=>d.l>left.r&&d.r<right.l&&Math.abs(d.y-left.y)<5*u);
        if(!ink.length)continue;
        labels.push(bounds(ink));
      }
      const grouped=new Set();
      const tuplet=d=>{
        const n=W.parse(d.token)[0];
        d.token=n.degree+W.formatLen(n.len*2/3);
        grouped.add(d);
      };
      for(const v of labels){
        if(v.h<6*u||v.h>11*u||v.w<3*u||v.w>9*u)continue;
        const left=rules.find(d=>Math.abs(v.x-d.r-7*u)<3*u&&Math.abs(d.y-v.y)<2*u);
        const right=rules.find(d=>Math.abs(d.l-v.x-7*u)<3*u&&Math.abs(d.y-v.y)<2*u);
        if(!left||!right||Math.abs(left.w-right.w)>4*u)continue;
        const sub=notes.filter(d=>d.x>left.l-2*u&&d.x<right.r+2*u);
        if(sub.length<2||sub.length>3||Math.abs(sub[0].x-left.l)>6*u||Math.abs(sub.at(-1).x-right.r)>6*u)continue;
        const mark=readGlyph(m,v,'01234567');
        if(mark.c!=='3'&&mark.q>.72)continue;
        sub.forEach(tuplet);
      }
      // At a bar boundary the remaining tuplet can be a lone note with a
      // centred 3, no bracket. Only accept this in the triplet label lane.
      const offset=21.5+4.2*Math.max(0,...notes.map(d=>d.oct));
      for(const d of notes){
        if(grouped.has(d))continue;
        for(const dy of [offset,offset+8]){
          const ink=marks.filter(v=>Math.abs(d.x-v.x)<4*u&&Math.abs(Y-v.y-dy*u)<5.5*u&&v.w<=9*u);
          if(!ink.length)continue;
          const v=bounds(ink);
          if(v.h<6*u||v.h>11*u||v.w<3*u||v.w>9*u||Math.abs(v.x-d.x)>2*u||Math.abs(Y-v.y-dy*u)>2*u)continue;
          // Exclude a fragment of a pickup label or other neighbouring text.
          if(marks.some(p=>Math.abs(p.y-v.y)<4*u&&p.l<v.r+3*u&&p.r>v.l-3*u&&!ink.includes(p)))continue;
          const q=readGlyph(m,v,'3').q;
          if(q>.64&&q>=readGlyph(m,v,'01234567').q-.04){tuplet(d);break;}
        }
      }
    }
    return symbols;
  }
  function header(m,parts,staves,rows) {
    const top=staves[0]?.t||rows[0]?.y||0;
    const area=parts.filter(p=>p.b<top&&p.x<m.w*.45&&p.h>=6);
    const eq=parts.filter(p=>p.y<top&&p.x<m.w*.43&&p.h<=p.w*(rows[0]?.paired ? .48 : .42)&&p.w>=5);
    let key=null,meter=null,base=null;
    for(let x of eq) {
      if(!eq.some(e=>e!==x && Math.abs(e.x-x.x)<2 && Math.abs(e.y-x.y)<x.w*.85))continue;
      const one=area.find(b=>b.r<x.l&&x.l-b.r<x.w*1.6&&Math.abs(x.y-b.y)<x.w*.75);
      if(!one||readGlyph(m,one,'01234567').c!=='1')continue;
      if(rows[0]?.paired&&!meter){
        // Compact layouts centre the meter, and JPEG may join one or both
        // digits to the slash. Read the two outer digits independently.
        const {u}=rows[0].paired;
        const band=parts.filter(b=>b.x>one.x+65*u&&b.x<m.w*.58&&Math.abs(b.y-one.y)<3*u&&
          b.h>8.5*u&&b.h<16.5*u).sort((a,b)=>a.x-b.x);
        const marks=band.filter(b=>b.r-band[0].l<25*u);
        if(marks.length){
          const box=bounds(marks);
          if(box.w>18*u&&box.w<24*u){
            const w=Math.round(box.w*.39);
            const num=readGlyph(m,{...box,w},'23456789'),den=readGlyph(m,{...box,l:box.r+1-w,w},'248');
            if(num.q>.69&&den.q>.69)meter=num.c+'/'+den.c;
          }
        }
      }
      const letter=area.find(b=>b.l>x.r&&b.l-x.r<x.w*1.75&&Math.abs(x.y-b.y)<x.w*.82&&b.h>=one.h*.74&&b.w<=one.h*1.28);
      if(!letter)continue;
      const v=readGlyph(m,letter,'CDEFGAB');
      if(v.q>.61) key=W.keyNumber(v.c);
      if(rows[0]?.paired){
        const u=rows[0].paired.u;
        const band=area.filter(b=>b.x>letter.r&&Math.abs(b.y-one.y)<3*u&&b.h>8.5*u&&b.h<16.5*u).sort((a,b)=>a.x-b.x);
        const suffix=band.filter(b=>b.x-letter.r<22*u);
        if(suffix.length){
          const octave=readGlyph(m,suffix.at(-1),'234567');
          if(octave.q>.72)base=+octave.c-4;
          if(key!=null&&suffix.length>1&&readGlyph(m,suffix[0],'#b').c==='#')key=pc(key+1);
        }
        const marks=band.filter(b=>b.x>letter.r+35*u);
        if(marks.length>=3){
          const [a,slash,b]=marks;
          if(slash.w<6*u&&Math.abs(b.x-a.x-13.35*u)<3*u){
            const num=readGlyph(m,a,'23456789'),den=readGlyph(m,b,'248');
            if(num.q>.69&&den.q>.69)meter=num.c+'/'+den.c;
          }
        }
        break;
      }
      const digits=area.filter(b=>b.x>letter.r&&b.x-letter.r<one.h*2.1&&Math.abs(b.y-one.y)<one.h*1.04&&b.h>one.h*.35&&b.h<=one.h);
      if(digits.length===2) {
        digits.sort((a,b)=>a.y-b.y);
        meter=readGlyph(m,digits[0],'23456').c+'/'+readGlyph(m,digits[1],'248').c;
      }
      break;
    }
    return {key,meter,base};
  }
  // Read the lower line independently. Each visible hole, ring and slide
  // identifies a pitch, so the most consistent difference with the numbered
  // notes can recover a cropped or blurred tonic and octave.
  function tabRoot(m,parts,rows){
    const {byHole}=W.holes(),votes=new Map(),evidence=[];
    let total=0;
    for(const row of rows){
      const {u}=row.paired,y=row.y+47*u;
      const lower=parts.filter(b=>b.y>y-3*u&&b.y<y+29*u);
      for(const n of row.notes){
        if(!+n.c)continue;
        const zone=lower.filter(b=>Math.abs(b.x-n.x)<9*u&&Math.abs(b.y-y)<2.5*u);
        const digits=zone.filter(b=>b.h>u*9&&b.h<u*16&&b.w<13*u).sort((a,b)=>a.x-b.x);
        if(!digits.length||digits.length>2)continue;
        const chars=digits.map(b=>readGlyph(m,b,'0123456789'));
        if(chars.some(b=>b.q<.65))continue;
        const hole=Number(chars.map(b=>b.c).join(''));
        const draw=zone.some(b=>b.h>u*24&&b.h<u*31&&Math.abs(b.w-b.h)<u*3);
        const slide=lower.some(b=>Math.abs(b.x-n.x)<2.5*u&&Math.abs(b.y-y-26*u)<2.5*u&&b.h>11*u&&b.h<19*u);
        const pitch=byHole[hole-1]?.find(f=>f.d===draw&&f.p===slide)?.midi;
        if(!pitch)continue;
        const root=pitch-W.natural[n.c-1]-n.oct*12-(n.acc==='#'?1:n.acc?-1:0);
        votes.set(root,(votes.get(root)||0)+1);
        evidence.push({n,pitch});
        total++;
      }
    }
    for(const [root,count] of votes)if(count>=3&&count>=total*.68&&root>=36&&root<=107){
      // Check visually ambiguous digits against independent fingering. A
      // close second glyph must also account for the exact printed pitch.
      for(const {n,pitch} of evidence){
        if(n.q>.88||n.tie||n.tieIn||n.tieOut)continue;
        const delta=pitch-root-12*n.oct-(n.acc==='#'?1:n.acc?-1:0);
        const alt=String(W.natural.indexOf(delta)+1);
        if(alt==='0'||alt===n.c)continue;
        const glyph=readGlyph(m,n,alt);
        if(glyph.q<.76||glyph.q<n.q-.035)continue;
        n.c=alt;n.token=n.token.replace(/[1-7]/,alt);n.q=glyph.q;
      }
      return root;
    }
    return null;
  }
  function findBase(m,rows,all,key) {
    const letter=[0,1,1,2,2,3,3,4,5,5,6,6][key??0];
    const scores=[0,0,0];
    rows.forEach((row,i)=>{
      const s=row.staff;
      if(!s)return;
      for(const b of all[i]){
        if(!+b.c)continue;
        scores.forEach((_,o)=>{
          const dy=letter+7*(o+b.oct)+Number(b.c)-3;
          const y=s.b-dy*s.g/2;
          let t=0,count=0;
          for(let v=Math.round(y-s.g*.42);v<=y+s.g*.42;v++){
            if(s.group.some(f=>v>=f.l&&v<=f.r))continue;
            for(let u=Math.round(b.x-s.g*.53);u<=b.x+s.g*.53;u++) {
              t+=m.a[m.w*v+u]||0;count++;
            }
          }
          scores[o]+=t/(count||1);
        });
      }
    });
    const base=scores.indexOf(Math.max(...scores));
    // Only override an octave when the printed staff supplies direct evidence.
    rows.forEach((row,i)=>{
      const s=row.staff;
      if(!s)return;
      const matched=staffHeads(m,s,i===0).heads;
      for(const b of all[i]){
        if(!+b.c)continue;
        const hit=matched.find(v=>Math.abs(v.x-b.x)<s.g*.55 && v.q>.71);
        const at=hit?(hit.step+3-letter-Number(b.c))/7-base:NaN;
        if(Number.isInteger(at)&&Math.abs(at)<=2) {
          b.oct=at;
          b.token=b.token.replace(/^([#b]?\d)[',]*/,v=>b.acc+b.c+(at<0?',':"'").repeat(Math.abs(at)));
          continue;
        }
        const power=oct=>{
          const y=s.b-(letter+7*(base+oct)+Number(b.c)-3)*s.g/2;
          let n=0,t=0;
          for(let v=Math.round(y-s.g*.34);v<=y+s.g*.34;v++) {
            if(s.group.some(f=>v>=f.l && v<=f.r))continue;
            for(let u=Math.round(b.x-s.g*.39);u<=b.x+s.g*.39;u++) {n+=m.a[m.w*v+u]||0;t++;}
          }
          return n/(t||1);
        };
        if(power(b.oct)<.29) {
          for(const oct of [-1,0,1]) if(power(oct)>.77) {
            b.oct=oct;
            b.token=b.token.replace(/^([#b]?\d)[',]*/,v=>b.acc+b.c+(oct<0?',':"'").repeat(Math.abs(oct)));
            break;
          }
        }
      }
    });
    return base;
  }
  function textRows(all) {
    let str='';
    for(let i=0;i<all.length;i++){
      const row=all[i],after=all[i+1]?.[0];
      let words=[];
      for(let j=0;j<row.length;j++) {
        const b=row[j];
        let token=b.token;
        if(b.c==='-'){
          if(!words.length||words.at(-1).bar) continue;
          words.at(-1).extra++;
          if(b.bar)words.at(-1).bar=true;
          continue;
        }
        // tieOut is set only on the last note, even when duration dashes follow.
        words.push({token,extra:0,bar:b.bar,tie:b.tie||(after&&b.tieOut&&after.tieIn&&b.c===after.c&&b.c!=='0'&&b.oct===after.oct&&b.acc===after.acc)});
      }
      for (let j=0;j<words.length;j++) {
        const b=words[j]; let word=b.token;
        if(b.extra){
          try{const n=W.parse(word)[0];word=n.degree+W.formatLen(n.len+b.extra);}
          catch{word+=' -'.repeat(b.extra);}
        }
        str+=word+(b.tie?'~':'')+(b.bar&&j+1<words.length?' |':'')+' ';
      }
      if(words.length)str+='|\n';
    }
    return str.trim();
  }
  // Score tilted note-head templates on each diatonic staff position, masking staff lines.
  function staffHeads(m,s,first){
    const {w,h,a}=m,{g}=s;
    const ink=(x,y)=>a[Math.round(y)*w+Math.round(x)]||0;
    let candidates=[];
    let left=Math.max(s.l+g*3,0),right=Math.min(w,s.r-g*.5);
    const cols=new Uint16Array(w);
    for(let x=Math.round(s.l);x<=s.r;x++)for(let y=Math.round(s.t);y<=s.b;y++)cols[x]+=a[y*w+x];
    const bars=runs(cols,v=>v>=g*3.72).filter(b=>b.len<g*.7).map(b=>b.c);
    // For each staff position build masks once. Use surrounding whitespace to reject beams.
    for(let step=-5;step<=18;step++){
      let y=s.b-step*g*.5, inner=[],mid=[],outer=[],lows=[],highs=[];
      if(y<0||y>=h)continue;
      for(let v=Math.floor(y-.96*g);v<=y+.96*g;v++){
        if(s.group.some(line=>v>=line.l && v<=line.r))continue;
        const t=(v-y)/g;
        for(let u=-Math.floor(.92*g);u<=g*.92;u++){
          const q=u/g, dy=(t+q*.305);
          const d=(q/.605)**2+(dy/.457)**2;
          const k=v*w+u;
          if(d<=.33)inner.push(k);
          else if(d<.94)mid.push(k);
          else if(d>1.38 && Math.abs(t)>.16 && Math.abs(q)<.48)outer.push(k);
          if(t>.18 && d<.95)lows.push(k);
          if(t<-.18 && d<.95)highs.push(k);
        }
      }
      const value=(list,x)=>{
        let n=0;for(let j=0;j<list.length;j++)n+=a[x+list[j]]||0;
        return n/(list.length||1);
      };
      for(let x=Math.ceil(left);x<=right;x++){
        const rim=value(mid,x);
        if(rim<.39) continue;
        const center=value(inner,x), noise=value(outer,x), sides=Math.min(value(lows,x),value(highs,x));
        const open=center<.52;
        const score=.54*rim+.24*(open?1-center:center)+.22*sides-noise*.71;
        if(score<(open?.53:.66) || sides<.22)continue;
        candidates.push({x,y,step,q:score,open});
      }
    }
    candidates.sort((a,b)=>b.q-a.q);
    const selected=[];
    const blocked=new Uint8Array(w);
    for(const b of candidates){
      const {x,y}=b;
      if(blocked[x])continue;
      let bestStem=0,dir=0,xx=0,tip;
      for(const d of [1,-1]) for(let dx=Math.round(.36*g);dx<=g*.83;dx++){
        const u=x+dx*d;
        let length=0,miss=0;
        for(let v=1;v<=g*5;v++){
          if(ink(u,y-d*v)||ink(u+1,y-d*v)){length=v;miss=0;}
          else if(++miss>1)break;
        }
        if(length>bestStem){bestStem=length;dir=d;xx=u;tip=y-d*length;}
      }
      if(!b.open && bestStem<1.9*g)continue;
      if(b.open && bestStem<1.9*g && (b.q<.56 || b.step>12))continue;

      b.stem=bestStem/g;b.dir=dir;b.sx=xx;b.tip=tip;
      if(b.stem>1.85) {
        const tests=[];
        for(const side of [-1,1]){
          let counts=[];
          for(let k=-Math.ceil(.26*g);k<=1.45*g;k++) {
            let hits=0;
            for(let dx=2;dx<1.1*g;dx++)if(ink(xx+dx*side,tip+dir*k) && !s.group.some(line=>Math.round(tip+dir*k)>=line.l&&Math.round(tip+dir*k)<=line.r))hits++;
            counts.push(hits);
          }
          let beams=runs(counts,n=>n>g*.44).filter(r=>r.len>=Math.max(2,g*.25));
          tests.push(beams.length);
        }
        b.beams=Math.min(2,Math.max(...tests));
      }
      if(!b.open && b.beams===0){
        for(const side of [-1,1]){
          let thick=0;
          for(let dx=2;dx<g*1.2;dx++) {
            let count=0;
            for(let dy=-2;dy<g;dy++){
              const v=Math.round(tip+dir*dy);
              if(ink(xx+dx*side,v)&&!s.group.some(f=>v>=f.l&&v<=f.r))count++;
            }
            if(count>=2)thick++;
          }
          if(thick>=g*.62)b.beams=1;
        }
      }
      b.len=b.open ? b.stem>1.85?2:4:1/(2**(b.beams||0));
      selected.push(b);
      blocked.fill(1,Math.max(0,Math.floor(x-g*1.12)),Math.min(w,Math.ceil(x+g*1.12)));
    }
    return {heads:selected.sort((a,b)=>a.x-b.x),bars:bars.filter(x=>!selected.some(b=>Math.abs(x-b.x)<g))};
  }
  function fromStaff(m,staves,info,parts,opts) {
    if(!staves.length)throw Error('未定位到完整的五条谱线。请保持图片水平，并截取完整谱行。');
    const key=opts.key??info.key??0;
    let lines=[],all=[];
    const letter=[0,1,1,2,2,3,3,4,5,5,6,6][key];
    for(const [i,s] of staves.entries()) {
      const {heads,bars}=staffHeads(m,s,i===0);
      const {g}=s;
      const dots=parts.filter(b=>b.y>s.t-g*6 && b.y<s.b+g*4 && b.h<=g*.6 && b.w<=g*.6 && b.n>=Math.max(2,g*g*.029) && Math.abs(b.w-b.h)<.33*g);
      const onLine=v=>s.group.some(f=>v>=f.l&&v<=f.r);
      const ink=(x,y)=>m.a[m.w*Math.round(y)+Math.round(x)]||0;
      const changes={};
      for(let j=0;j<heads.length;j++){
        const b=heads[j];
        const d=b.step+2-letter;
        let midi=60+key+12*Math.floor(d/7)+W.natural[(d+70)%7];
        const x0=Math.round(b.x-2.04*g), x1=Math.round(b.x-.79*g), stems=[];
        for(let x=x0;x<=x1;x++){
          let t=Infinity,u=-Infinity,k=0;
          for(let y=Math.round(b.y-1.54*g);y<=b.y+1.48*g;y++){
            if(!onLine(y)&&ink(x,y)){t=Math.min(t,y);u=Math.max(u,y);k++;}
          }
          if(k>g*1.12 && u-t>1.57*g)stems.push({x,t,u,k});
        }
        const prev=heads[j-1], next=heads[j+1];
        if(!prev||bars.some(x=>x>prev.x&&x<b.x))for(const v in changes)delete changes[v];
        if(stems.length && !bars.some(x=>x>=x0-1&&x<=x1+1) && (!prev || b.x-prev.x>g*2.9)){
          const first=stems[0],last=stems.at(-1);
          const nat=60+12*Math.floor((b.step+2)/7)+W.natural[(b.step+72)%7];
          if(last.x-first.x>=g*.26)changes[b.step]=nat+((last.u-first.u)>.53*g?0:1);
          else if(first.t<b.y-g*1.14 && first.u<b.y+g*.88)changes[b.step]=nat-1;
        }
        if(changes[b.step]===undefined&&(!prev || b.x-prev.x>g*3.5)){
          const xStart=Math.round(b.x-3.3*g);
          for(let x=xStart;x<x1;x++){
            if(bars.some(l=>Math.abs(l-x)<g))continue;
            let stalk=0, bowl=0;
            for(let dy=-Math.floor(g*1.72);dy<=.48*g;dy++) {
              const v=Math.round(b.y)+dy;
              if(onLine(v))continue;
              if(ink(x,v)||ink(x+1,v))stalk++;
              if(dy>=-.55*g&&ink(x+Math.round(.43*g),v))bowl++;
            }
            if(stalk>g*1.39 && bowl>g*.26 && !ink(x,b.y+g) && !ink(x,b.y-g*2.15)){
              changes[b.step]=60+12*Math.floor((b.step+2)/7)+W.natural[(b.step+72)%7]-1;
              break;
            }
          }
        }
        midi=changes[b.step]??midi;
        const dot=dots.some(d=>d.x>b.x+.74*g && d.x<b.x+1.69*g && Math.abs(d.y-b.y)<=g*.72);
        if(dot)b.len*=1.5;
        b.token=W.degree(midi,60+key)+W.formatLen(b.len);
        b.bar=bars.some(x=>x>b.x && x<(next?.x||s.r+1));
      }
      // Check the connecting beam between adjacent stems where a staff line obscures the flag.
      for(let j=1;j<heads.length;j++){
        const a=heads[j-1],b=heads[j];
        if(a.bar||a.dir!==b.dir||a.open||b.open || b.x-a.x>7*g || ![a.len,b.len].includes(.5))continue;
        let hit=0,total=0;
        for(let x=a.sx+2;x<b.sx-1;x++){
          const y=a.tip+(b.tip-a.tip)*(x-a.sx)/(b.sx-a.sx);
          let amount=0;
          for(let v=-1;v<=.5*g;v++){
            if(!onLine(Math.round(y+a.dir*v))&&ink(x,y+a.dir*v))amount++;
          }
          total++;if(amount)hit++;
        }
        if(hit>total*.66)for(let b of [a,heads[j]])if(b.len===1){b.len=.5;b.token+='/';}
      }
      // Isolated rests have no stem and sit in the middle of the staff.
      const projection=new Uint16Array(m.w);
      for(let x=Math.ceil(s.l+(i?3.65:7.2)*g);x<=Math.min(s.r,m.w-1);x++){
        if(heads.some(b=>Math.abs(b.x-x)<g*1.5)||bars.some(b=>Math.abs(x-b)<g*.45))continue;
        for(let y=Math.ceil(s.t);y<s.b;y++)if(!onLine(y)&&ink(x,y))projection[x]++;
      }
      const rests=[];
      for (const r of runs(projection,k=>k>0)) {
        if(r.len<g*.64 || r.len>g*1.72)continue;
        let t=Infinity,u=-Infinity,n=0;
        for(let x=r.l;x<=r.r;x++)for(let y=Math.ceil(s.t);y<s.b;y++){
          if(!onLine(y)&&ink(x,y)){n++;t=Math.min(t,y);u=Math.max(u,y);}
        }
        if((u-t)<g*1.58||(u-t)>g*3.24 || Math.abs((s.t+s.b-t-u)*.5)>g*.45 ||n>g*g*1.43 || n<g*g*.33)continue;
        if(heads.some(b=>Math.abs(b.x-r.c)<2.34*g))continue;
        const len=(u-t)<g*2.22&&n<g*g*.79?.5:1;
        rests.push({x:r.c,y:(t+u)/2,q:.65,len,token:'0'+W.formatLen(len)});
      }
      heads.push(...rests);heads.sort((a,b)=>a.x-b.x);
      for(let j=0;j<heads.length;j++)heads[j].bar=bars.some(x=>x>heads[j].x && x<(heads[j+1]?.x||s.r+1));
      all.push(heads);
      lines.push(heads.map(b=>b.token+(b.bar?' |':'')).join(' '));
    }
    if(!all.flat().length)throw Error('五线谱中未找到清晰的音符。');
    return {mode:'staff',...info,key,base:0,staves,rows:all,text:lines.join('\n'),cut:m.threshold,
      diagnostics:all.map(row=>row.map(b=>[b.x,b.step,b.len,+b.q.toFixed(2)]))};
  }
  function analyze(pixels,options={}) {
    const m=grey(pixels,options.cut),parts=components(m),staves=lines(m);
    const groups=[],standard=findRows(m,parts,staves,groups);
    const paired=options.mode==='staff'?[]:pairedRows(m,pixels,groups,parts,staves);
    const usePairs=paired.length&&paired.length>=.75*staves.length&&paired.some(r=>r.notes.length>=2);
    const rows=usePairs?paired:standard,info=header(m,parts,staves,rows);
    if(options.mode==='staff'||(!rows.length&&staves.length&&options.mode!=='number'))return fromStaff(m,staves,info,parts,options);
    const all=rows.map(row=>rowTokens(m,parts,row));
    if(usePairs){
      const root=tabRoot(m,parts,rows);
      if(root!==null){
        info.key=pc(root);
        info.base=Math.floor(root/12)-5;
      }
    }
    const base=info.base??findBase(m,rows,all,info.key);
    const text=textRows(all);
    return {mode:'number', ...info, text,base,staves,rows:all,cut:m.threshold};
  }
  W.vision={analyze};
})();
