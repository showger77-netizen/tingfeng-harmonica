/* SVG score engraver. Bravura uses 4 staff spaces per em. */
(() => {
  'use strict';
  const W=window.Wind,{esc,pc}=W;
  const round=x=>+x.toFixed(2);
  const text=(x,y,s,size,cls='',anchor='middle')=>'<text class="'+cls+'" x="'+round(x)+'" y="'+round(y)+'" font-size="'+size+'" text-anchor="'+anchor+'">'+esc(s)+'</text>';
  const dot=(x,y,r=1.7)=>'<circle cx="'+round(x)+'" cy="'+round(y)+'" r="'+r+'"/>';
  const line=(x,y,u,v,width=1,cls='')=>'<path d="M'+round(x)+' '+round(y)+'L'+round(u)+' '+round(v)+'" stroke-width="'+width+'" class="line '+cls+'"/>';
  const rect=(x,y,w,h,cls,r=0)=>'<rect x="'+round(x)+'" y="'+round(y)+'" width="'+round(w)+'" height="'+round(h)+'" rx="'+r+'" class="'+cls+'"/>';
  const music=(x,y,code,g,anchor='start')=>text(x,y,String.fromCodePoint(code),g*4,'music',anchor);
  function spelling(m,key) {
    const flats=[1,3,5,8,10].includes(key);
    const pos=(flats?[0,1,1,2,2,3,4,4,5,5,6,6]:[0,0,1,1,2,3,3,4,4,5,5,6])[pc(m)];
    let step=(Math.floor(m/12)-5)*7+pos;
    let acc=pc(m)-W.natural[pos];
    if(key===6&&pc(m)===5){step--;acc=1;}
    
    return {step,acc};
  }
  function tonality(key){
    const fifths=[0,-5,2,-3,4,-1,6,1,-4,3,-2,5][key];
    const places=(fifths>0?[10,7,11,8,5,9,6]:[6,9,5,8,4,7,3]).slice(0,Math.abs(fifths));
    const alters={};
    for(const p of places)alters[p%7]=Math.sign(fifths);
    return {fifths,places,alters};
  }
  const binary=l=>Math.abs(l-2**Math.round(Math.log2(l)))<.00008;
  const tuplet=l=>binary(3*l);
  // Successive three-note groups, or a long and a short in the same triplet,
  // each need their own bracket. Do not merge across a bar line.
  function tripletSize(items,i){
    let count=1,sum=items[i].n.len;
    while(count<3&&items[i+count]&&tuplet(items[i+count].n.len)){
      sum+=items[i+count].n.len;count++;
      if(binary(sum))break;
    }
    return count;
  }
  const dotted=l=>[.1875,.375,.75,1.5,3,6].includes(l);
  function duration(l){
    if(tuplet(l)||dotted(l))l=tuplet(l)?l*1.5:l/1.5;
    const power=Math.round(Math.log2(l));
    return W.clamp(power,-4,2);
  }
  function position(notes,opt,width) {
    let bars=[],bar, scale=opt.zoom/100;
    const w=Math.max(210,width/scale);
    const staff=['all','staff'].includes(opt.mode),nums=['all','number'].includes(opt.mode);
    const key=pc(opt.root),signature=tonality(key);
    const left=staff?47+signature.places.length*9:10;
    const room=w-left-5;
    const compact=w<500;
    const min=compact?31:38;
    let rows=[],list=[],used=0;
    const flush=()=>{if(list.length){rows.push(list);list=[];used=0;}};
    for(let i=0;i<notes.length;i++){
      const n=notes[i],v=spelling(n.m??71,key);
      if(!bar){bar={notes:[],unit:0};bars.push(bar);}
      const dashes=Math.max(0,Math.min(3,Math.floor(n.len)-1));
      const measure=n.measure-(opt.pickup?1:0);
      const repeatPad=staff&&opt.repeat&&measure===opt.repeat[0]&&!bar.notes.length?13:0;
      const before=repeatPad+(n.meterChange?(staff?27:18):0);
      const after=staff&&opt.repeat&&measure===opt.repeat[1]&&n.bar?11:0;
      const unit=Math.min(room,min+(n.len<=.5?0:n.len<1.9?3:dashes*(nums?14:6))+(n.acc?4:0)+before+after);
      bar.unit+=unit;
      bar.notes.push({n,i,v,unit,dashes,before,after});
      if(n.bar)bar=null;
    }
    let usedTotal=0;
    for(const b of bars){
      const limit=room-(usedTotal===0&&staff?18:0);
      if(used && used+b.unit>limit){flush();usedTotal++;}
      for(let i=0;i<b.notes.length;){
        const v=b.notes[i],isTriple=tuplet(v.n.len);
        let count=isTriple?tripletSize(b.notes,i):1;
        let unit=b.notes.slice(i,i+count).reduce((s,a)=>s+a.unit,0);
        if(used && used+unit>room-(usedTotal===0&&staff?18:0)){flush();usedTotal++;}
        // Keep a group together at phone widths unless even a fresh row is too narrow.
        const wide=room-(usedTotal===0&&staff?18:0);
        while(count>1&&unit>wide*1.06){count--;unit-=b.notes[i+count].unit;}
        if(isTriple)v.triplet=count;
        for(let j=0;j<count;j++)list.push(b.notes[i++]);
        used+=unit;
      }
    }
    flush();
    // Share complete bars between the last two rows when a short ending is stranded.
    if(rows.length>1) {
      const last=rows.at(-1),prior=rows.at(-2);
      const cut=prior.findLastIndex((n,j)=>j>0&&prior[j-1].n.bar);
      if(cut>0&&prior.at(-1).n.bar&&!last[0].n.hold){
        const sum=a=>a.reduce((v,b)=>v+b.unit,0);
        const prevWidth=sum(prior),lastWidth=sum(last),move=sum(prior.slice(cut));
        const balance=lastWidth<room*.38&&prevWidth-lastWidth>move;
        if(move+lastWidth<room&&(balance||last.every(b=>b.n.m===null)))last.unshift(...prior.splice(cut));
      }
    }
    for(let i=0;i<rows.length;i++) {
      const row=rows[i], start=left+(i===0&&staff?18:0);
      const total=row.reduce((v,b)=>v+b.unit,0);
      const factor=Math.min(i===rows.length-1?1.8:2.5,(w-start-3)/total);
      let x=start;
      for(const item of row) {
        item.x=x;item.span=item.unit*factor;
        item.cx=x+item.before+(item.span-item.before-item.after)/(2+(nums?item.dashes*.86:item.dashes*.22));
        x+=item.span;
      }
      row.end=x;
    }
    return {w,rows,staff,nums,key,signature,scale};
  }
  function beams(row,yFor,mid,g,meter) {
    const eligible=a=>a&&a.n.m!=null&&a.n.m>=48&&a.n.m<=101&&duration(a.n.len)<0&&!tuplet(a.n.len);
    const beat=a=>Math.floor((a.n.local+.00001)/(/^(6|9|12)\/8$/.test(a.n.meter||meter)?1.5:1));
    let str='';
    for(let j=0;j<row.length;j++){
      if(!eligible(row[j]))continue;
      let k=j;
      while(k+1<row.length&&eligible(row[k+1])&&!row[k].n.bar&&beat(row[k+1])===beat(row[j]))k++;
      if(k===j)continue;
      const list=row.slice(j,k+1);
      const ys=list.map(a=>yFor(a.v.step));
      const dir=ys.reduce((t,n)=>t+n-mid,0)>0?1:-1;
      const slope=W.clamp((ys.at(-1)-ys[0])*.48,-g*.87,g*.87)/(list.at(-1).cx-list[0].cx);
      const offset=a=>(a.cx-list[0].cx)*slope;
      const h=list.map((a,l)=>ys[l]-dir*g*(3.1+Math.max(0,-duration(a.n.len)-1)*.45)-offset(a));
      const base=(dir===1?Math.min:Math.max)(...h);
      list.forEach(a=>a.beam={dir,x:a.cx+dir*4.58,y:base+offset(a),depth:-duration(a.n.len)});
      const y=x=>base+(x-list[0].beam.x)*slope;
      function beam(x1,x2,layer){
        const y1=y(x1)+dir*layer*5.25,y2=y(x2)+dir*layer*5.25;
        return '<path d="M'+round(x1)+' '+round(y1)+'L'+round(x2)+' '+round(y2)+'v'+(dir*3.3)+'L'+round(x1)+' '+round(y1+dir*3.3)+'Z"/>';
      }
      str+=beam(list[0].beam.x-.52,list.at(-1).beam.x+.52,0);
      for(let l=1;l<4;l++)for(let t=0;t<list.length;t++){
        const b=list[t].beam;if(b.depth<=l)continue;
        if(list[t+1]?.beam.depth>l)str+=beam(b.x,list[t+1].beam.x,l);
        else if(!(list[t-1]?.beam.depth>l))str+=beam(b.x,b.x+(t>0?-9:9),l);
      }
      j=k;
    }
    return str;
  }
  function render(el,notes,opt){
    if(!notes.length){el.replaceChildren();return [];}
    const {w,rows,staff,nums,signature}=position(notes,opt,opt.width||el.clientWidth||700);
    const {places,fifths,alters}=signature, gap=8.9;
    let state={},svg='';
    for(let ri=0;ri<rows.length;ri++){
      const row=rows[ri],last=ri===rows.length-1;
      const high=Math.max(10,...row.map(b=>b.n.m===null||b.n.m>101?10:b.v.step));
      const low=Math.min(2,...row.map(b=>b.n.m===null||b.n.m<48?2:b.v.step));
      const bottom=staff?74+(high-10)*gap*.5:0;
      const top=bottom-gap*4, mid=bottom-gap*2;
      const hasTriplet=row.some(b=>b.triplet);
      const upper=Math.max(0,...row.map(({n})=>n.oct));
      const ties=row.some(b=>b.n.tie||b.n.hold);
      // Leave distinct lanes for octave dots, ties and triplet brackets.
      const clearance=nums?19+upper*4.2+(ties?8:0):(ties?25:13);
      const extra=Math.max(0,clearance+(hasTriplet?35:20)-45);
      const numY=staff?bottom+45+(2-low)*gap*.5+extra:47+extra;
      const lower=Math.max(0,...row.map(({n})=>n.oct<0?6+Math.max(0,-duration(n.len))*3+(-n.oct-1)*4.2:0));
      const tabY=nums?numY+Math.max(40,lower+20):(staff?numY+1:46+extra);
      const tripletY=(nums?numY:tabY)-clearance-5;
      const height=tabY+(row.some(b=>b.n.f?.p)?43:29);
      const yFor=step=>bottom-(step-2)*gap/2;
      const end=Math.min(w-1,row.end);
      let back='',fixed='',front=staff?beams(row,yFor,mid,gap,opt.meter):'';
      const timeSign=(x,meter)=>meter.split('/').map((s,j)=>[...s].map((c,k)=>
        music(x+10*(k-(s.length-1)/2),top+(1+2*j)*gap,0xe080+Number(c),gap,'middle')).join('')).join('');
      if(staff) {
        for(let k=0;k<5;k++)fixed+=line(1,top+k*gap,end,top+k*gap,1,'staff-line');
        fixed+=line(1,top,1,bottom,1.25);
        fixed+=music(5,bottom-gap,0xe050,gap);
        places.forEach((p,j)=>fixed+=music(32+j*9,yFor(p),fifths>0?0xe262:0xe260,gap));
        if(!ri&&!row[0].n.meterChange)fixed+=timeSign(42+places.length*9,opt.meter);
      }
      for(let j=0;j<row.length;j++){
        const a=row[j],{n,v,i,x,cx,span}=a,next=row[j+1];
        const start=i===0||notes[i-1].bar;
        const measure=n.measure-(opt.pickup?1:0);
        const d=duration(n.len), dashed=n.len>=2 && a.dashes>0, hasPitch=n.m!==null;
        const hidden=hasPitch && (n.m<48||n.m>101);
        const y=hasPitch&&!hidden?yFor(v.step):mid;
        const dir=a.beam?.dir??(y>mid?1:-1);
        const accidental=state[v.step]??alters[(v.step+70)%7]??0;
        if(start||j===0){
          let label=(measure===0?'弱起':measure)+(start?'':' ·');
          if(n.meterChange){
            label+='  '+n.meterChange;
            if(staff)fixed+=timeSign(x+a.before-13,n.meterChange);
          }
          const rep=opt.repeat;
          if(rep && start && measure===rep[0])label+=' 反复起点';
          if(rep && start && (measure===rep[1]||measure===rep[1]+1))label+=measure===rep[1]?' 一房':' 二房';
          const chord=opt.chords?.[n.measure-1];
          if(opt.showChords && start && chord&&chord!=='_')label+='   '+chord;
          fixed+=text(x+2,15,label,11,'bar-count','start');
        }
        if(opt.repeat && start && measure===opt.repeat[0] && staff){
          const u=x+3;
          fixed+=line(u,top,u,bottom,2.3)+line(u+4,top,u+4,bottom,1)+dot(u+9,mid-4)+dot(u+9,mid+4);
        }
        const playable=hasPitch&&!!n.f;
        let cls='cell'+(n.hold?' held':'')+(playable&&n.f.d?' draw':'')+(playable&&n.f.p?' push-key':'')+(hasPitch&&!n.f?' out':'')+(i>=opt.a && i<=opt.b && opt.a!=null && opt.b!=null?' section':'');
        let hints=hasPitch?W.pitchName(n.m)+'，'+W.fingering(n.f)+(n.hold?'，延续上音':''):'休止';
        hints+=(n.len?'，'+(+n.len.toFixed(3))+' 拍':'');
        back+='<g class="'+cls+'" data-i="'+i+'" aria-label="'+esc(hints)+'" role="button"><title>'+esc(hints)+'</title>'+rect(x+1,19,span-2,height-23,'hit',7)+rect(x+span*.5-7,19,14,3,'cap',1.5)+'</g>';
        let parts='';
        if(staff) {
          if(!hasPitch) {
            const rest=0xe4e5-d;
            parts+=music(cx,d===2?mid-gap:mid,rest,gap,'middle');
            if(dotted(n.len))parts+=dot(cx+10,mid-gap/2,1.55);
          }else if(hidden){
            parts+=text(cx,mid+4,W.pitchName(n.m),12,'range');
          }else{
            for(let u=0;u>=v.step;u-=2)parts+=line(cx-8,yFor(u),cx+8,yFor(u),1.1);
            for(let u=12;u<=v.step;u+=2)parts+=line(cx-8,yFor(u),cx+8,yFor(u),1.1);
            if(accidental!==v.acc&&!n.hold){
              parts+=music(cx-12,y,v.acc===1?0xe262:v.acc===-1?0xe260:0xe261,gap,'middle');
              state[v.step]=v.acc;
            }
            const glyph=d===2?0xe0a2:d===1?0xe0a3:0xe0a4;
            parts+=music(cx,y,glyph,gap,'middle');
            const sx=cx+dir*4.58,ty=a.beam?.y??(y-dir*gap*3.2);
            if(d<2)parts+=line(sx,y-dir*.45,sx,ty,1.12);
            if(d<0&&!a.beam){
              const flag=0xe240+(-d-1)*2+(dir<0?1:0);
              parts+=music(sx-.56,ty,flag,gap);
            }
            if(dotted(n.len))parts+=dot(cx+10,y-((v.step%2)===0?gap/2:0),1.55);
            if(n.tie||(!j&&n.hold)){
              const ty=y+dir*6;
              const arc=(from,to)=>'<path class="line tie" stroke-width="1.25" d="M'+from+' '+ty+'Q'+(from+to)/2+' '+(ty+10*dir)+' '+to+' '+ty+'"/>';
              if(!j&&n.hold)parts+=arc(x,cx-4);
              if(n.tie)parts+=arc(cx+4,next?next.cx-4:end);
            }
          }
        }
        if(nums){
          const ny=numY;
          parts+=text(cx,ny,n.n,19,'digit');
          if(n.acc)parts+=text(cx-11,ny-5,n.acc==='b'?'♭':'♯',15,'digit');
          if(dotted(n.len)&&n.len<2)parts+=dot(cx+9,ny-7,1.8);
          for(let k=0;k<Math.abs(n.oct);k++)parts+=dot(cx,n.oct<0?ny+6+Math.max(0,-d)*3+k*4.2:ny-20-k*4.2,1.65);
          for(let l=0;l<-d;l++){
            const group=/^(6|9|12)\/8$/.test(n.meter||opt.meter)?1.5:1;
            const join=next&&!n.bar&&-duration(next.n.len)>l&&Math.floor((n.local+.00001)/group)===Math.floor((next.n.local+.00001)/group);
            parts+=line(cx-8,ny+3+l*3,join?next.cx-8:cx+8,ny+3+l*3,1.35);
          }
          if(dashed)for(let q=0;q<a.dashes;q++){
            let u=cx+(span+x-cx-a.after)*(q+1)/(a.dashes+.5);
            parts+=line(u-4,ny-6,u+4,ny-6,1.7);
          }
          if(n.tie || (j===0&&n.hold)) {
            const y=ny-19-(n.oct>0?6+(n.oct-1)*4.2:0);
            const arc=(from,to)=>'<path class="line tie" d="M'+round(from)+' '+y+'Q'+round((from+to)/2)+' '+(y-10)+' '+round(to)+' '+y+'" stroke-width="1.1"/>';
            if(!j&&n.hold)parts+=arc(x,cx);
            if(n.tie)parts+=arc(cx,next?.cx||end);
          }
        }
        if(a.triplet){
          const stop=j+a.triplet-1,endX=row[stop].cx,ty=tripletY;
          parts+=text((cx+endX)/2,ty,'3',12,'bar-count triplet');
          if(stop>j)parts+=line(cx-2,ty-4,(cx+endX)/2-7,ty-4,1)+line((cx+endX)/2+7,ty-4,endX+2,ty-4,1);
        }
        if(playable) {
          const f=n.f;
          if(f.d)parts+='<circle class="line ring" cx="'+round(cx)+'" cy="'+round(tabY)+'" r="12.8" stroke-width="1.65"/>';
          parts+=text(cx,tabY+6,f.h,17,'hole');
          if(f.p)parts+='<path class="press-path" d="M'+round(cx)+' '+(tabY+33)+'v-14m-5 5 5-5 5 5"/>';
          if(n.hold&&!nums)parts+=text(cx,tabY-16,'⌒',13,'hole');
        }else parts+=text(cx,tabY+5,hasPitch?'×':'–',18,'rest');
        if(n.bar||j===row.length-1) {
          const u=x+span-.35;
          if(staff)parts+=line(u,top,u,bottom,1.1);
          parts+=line(u,nums?numY-19:tabY-12,u,tabY+12,1,'divider');
          if(last&&j===row.length-1&&staff)parts+=line(u-3,top,u-3,bottom,2.3);
          if(opt.repeat && measure===opt.repeat[1] && n.bar && staff)parts+=line(u-4,top,u-4,bottom,2.1)+dot(u-9,mid-4)+dot(u-9,mid+4);
        }
        if(n.bar)state={};
        front+='<g class="notation'+(n.hold?' held':'')+'">'+parts+'</g>';
      }
      svg+='<svg xmlns="http://www.w3.org/2000/svg" class="system" viewBox="0 0 '+round(w)+' '+round(height)+'" aria-label="谱行 '+(ri+1)+'">'+back+'<g pointer-events="none">'+fixed+front+'</g></svg>';
    }
    el.innerHTML=svg;
    return [...el.querySelectorAll('.cell')];
  }
  W.score={render,position,spelling,tonality};
})();
