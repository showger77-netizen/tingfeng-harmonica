"""Check engraved PNGs on small screens and run the score layout through all tracks.
Usage: python tests/picture_layout.py [catalog] [pack]
"""
from browser_lab import lab,OUT
import sys,json
with lab(width=320,height=840) as p:
    js=p.evaluate
    # Use the browser's own PNG decoder, then view a full-width image as on a phone.
    for width,mode in [(320,'all'),(390,'number'),(430,'tab'),(640,'staff'),(960,'all')]:
        p.set_viewport_size({'width':width,'height':820})
        data=js("""async ([width,mode])=>{
          const W=Wind,root=72;
          const song={name:'星のメロディー · The sound of the wind 远方的回声'.repeat(2).slice(0,80),
            author:'作曲 / 编曲 · 曲谱识读与吹吸转换练习 風の音 '.repeat(4).slice(0,80),
            src:"1':1/3 2':1/3 #4':1/3 5':1/3 6':1/3 7':1/3 2:2/3 1:1/3 1  | 1:2~ 1:2~ | 1~ 1:2 0 | 0:1.5 1/ #4/ #5/ 6 | 1:2 0:2 |",
            root,bpm:92,meter:'4/4',repeat:[1,4]};
          const opt={root,mode,bpm:song.bpm,meter:song.meter,zoom:100,pref:'low',highD:false,repeat:song.repeat};
          const ns=W.arrange(W.parse(song.src,root,song.meter),0),canvas=await W.picture.prepare(song,ns,opt);
          const png=await canvas.page(0),score=await W.picture.read(png);
          const target=document.createElement('div');W.score.render(target,ns,{...opt,width:256});
          const svg=target.querySelectorAll('svg');
          const img=document.createElement('img');img.src=URL.createObjectURL(png);await img.decode();
          URL.revokeObjectURL(img.src);
          document.getElementById('testPNG')?.remove();
          img.id='testPNG';img.style='width:100vw;height:auto;position:fixed;top:0;left:0;z-index:1000000;box-shadow:0 0 0 100vh white';
          document.body.append(img);
          return {name:score.name===song.name,author:score.author===song.author,repeat:score.repeat,
            count:score.count,notes:ns.length,w:img.naturalWidth,h:img.naturalHeight,triplets:target.querySelectorAll('text.triplet').length,
            beats:ns.at(-1).beat+ns.at(-1).len,rows:svg.length,ties:target.querySelectorAll('.tie').length};
        }""",[width,mode])
        print(width,mode,data,flush=True)
        assert data['w']*data['h']<=16000000 and data['h']<=15000
        assert data['name'] and data['author'] and data['repeat']==[1,4] and data['count']==data['notes']
        assert data['triplets']==3,data
        if mode!='tab':assert data['ties']>=3,data
        p.screenshot(path=OUT/f'png-layout-{width}.png')
    js("document.getElementById('testPNG').remove()")
    # Verify separate incoming and outgoing arcs on a note held over a line.
    split=js("""()=>{
      const W=Wind,el=document.createElement('div');
      W.score.render(el,W.arrange(W.parse('1:2 1:2~ | 1~ 1:2 0 |',72),0),{root:72,mode:'all',meter:'4/4',width:220,zoom:100});
      const n=el.querySelectorAll('.system')[1].querySelector('.notation.held');
      return n.querySelectorAll('.tie').length;
    }""")
    assert split==4,split
if 'catalog' in sys.argv:
  with lab() as p:
    js=p.evaluate
    total=js("Wind.library.length")
    results=[]
    for i in range(0,total,50):
        output=js("""async ([idx,count])=>{
          const W=Wind,rows=[];
          for(const song of W.library.slice(idx,idx+count)){
            const raw=W.parse(song.src,song.root,song.meter);
            const tones=raw.filter(n=>n.m!=null).map(n=>n.m);
            const shifts=[0,60-Math.min(...tones),97-Math.max(...tones)];
            const shots=[],errors=[];
            for(const shift of new Set(shifts)){
              const opts={root:song.root+shift,mode:'all',meter:song.meter,bpm:song.bpm,zoom:100,
                pickup:song.pickup,repeat:song.repeat,highD:false,pref:'near'};
              const ns=W.arrange(raw,shift,false,'near'),src=W.serialize(ns);
              const read=W.parse(src,opts.root,opts.meter);
              if(read.some((n,j)=>n.m!==ns[j].m||n.bar!==ns[j].bar||n.tie!==ns[j].tie||
                Math.abs(n.len-ns[j].len)>1e-10))errors.push('changed notation');
              if(opts.root<36||opts.root>107)errors.push('unsupported key');
              const back=W.picture.extra({...song,root:opts.root,reference:song.id},read,!!opts.pickup);
              if(back.reference!==song.id)errors.push('reference');
              if(JSON.stringify(back.repeat)!==JSON.stringify(song.repeat))errors.push('repeat');
              for(const width of [230,414,876]){
                const {w,rows}=W.score.position(ns,opts,width);
                let cells=0;
                for(const row of rows){
                  if(row.end>w+.001||row[0].x<0)errors.push('line overflow');
                  for(const a of row){
                    if(a.n.f?.d&&(a.cx-a.x<13.5||a.x+a.span-a.cx<13.5))errors.push('ring ' +width);
                    if(a.i!==cells++)errors.push('index');
                  }
                }
                if(cells!==ns.length)errors.push('dropped notes');
              }
              shots.push(shift);
            }
            const opts={root:song.root,mode:'all',meter:song.meter,bpm:song.bpm,zoom:100,pickup:song.pickup,repeat:song.repeat,
              chords:song.chords,showChords:true,pref:'low',highD:false};
            const png=await W.picture.prepare(song,W.arrange(raw,0),opts);
            rows.push({id:song.id,pages:png.count,charts:shots.length,events:raw.length,errors:[...new Set(errors)]});
          }
          return rows;
        }""",[i,50])
        results.extend(output)
        if i%400==0:print(i,'of',total,flush=True)
        if i%250==0 and hasattr(p,'request_gc'):p.request_gc()
    (OUT/'png-catalog.json').write_text(json.dumps(results,ensure_ascii=False),encoding='utf8')
    issues=[v for v in results if v['errors']]
    print('scores',len(results),'charts',sum(v['charts']for v in results),'events',sum(v['events']for v in results),
          'pages',sum(v['pages']for v in results),'problems',len(issues),issues[:6],flush=True)
    assert not issues
